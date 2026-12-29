"""Freeze, audit or grade paired Muse records from a verified publisher draw. Offline only."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tarfile
from datetime import datetime
from pathlib import Path
from typing import Any

import _publisher_bigcodebench as libraries
import _publisher_evalplus as python_grader
import _publisher_ifeval as writing
import _publisher_reasoning as grader
import draw_muse_sample as sampling
import muse_evalplus as coding
import muse_reasoning as reasoning
import report_muse_population as audit
from _confirmation import PAIRS_PER_WINDOW, check_enrollments, publisher_digest, window_digest
from _muse_pair import ARMS, encode, options, pinned, sha256
from _muse_windows import Block, History, audit_windows, freeze, verify
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _windows_appcontainer import checked_path

ROOT = Path(__file__).resolve().parents[1]


def task_text(family: str, key: str, prompt: str) -> str:
    """Apply the same output convention to both arms, without reading reference answers."""
    if family in {"humaneval", "mbpp", "bigcodebench"}:
        return coding.PREFIX + prompt
    if family in {"gsm8k", "bbh"}:
        source = key.split("/")[0]
        return reasoning.PROMPTS[list(reasoning.DATA).index(source)] + "\n\n" + prompt
    if family == "ifeval":
        return prompt
    raise ValueError("Unsupported publisher")


def _subject(path: Path) -> dict[str, str]:
    subject = audit.read_draft(path)
    if (
        not isinstance(subject, dict)
        or set(subject) != {"model", "profile_revision"}
        or not all(isinstance(s, str) and s.strip() for s in subject.values())
    ):
        raise ValueError("Expected the frozen Muse deployment")
    return subject


def _guides(
    guides: Path, settings: dict[str, Any], subject: dict[str, str], drafts: dict[str, dict[str, Any]]
) -> dict[str, str]:
    prefixes = {}
    for family, draft in drafts.items():
        if draft["settings_sha256"] != sha256(encode(settings)) or draft["subject_sha256"] != sha256(encode(subject)):
            raise ValueError("Unreviewed subject or settings")
        guide = pinned(guides / (family + ".md"), draft["guidance_sha256"])
        text = guide.decode()
        if not text.strip() or len(guide) > 32768:
            raise ValueError("Expected a bounded nonempty guide")
        prefixes[family] = text
    return prefixes


def prepare(args: argparse.Namespace) -> tuple[dict[str, Block], History, dict[str, dict[str, Any]]]:
    """Bind the schedule to one snapshot of every unscored manifest and original task."""
    rows = list(audit.population(args))
    frame, pools = sampling.sampling_frame(rows, audit.read_draft(args.withhold) if args.withhold else [])
    sample = sampling.draw(audit.read_draft(args.plan), frame, pools)
    digest = sha256(encode(sample))
    pinned(args.check, digest)
    batch, drafts = sampling.check_batch(sample["studies"], digest, args.manifest)
    if batch != args.expect_batch:
        raise ValueError("Draft batch changed")
    subject = _subject(args.subject)
    settings = options(subject["model"])
    after = datetime.fromisoformat(args.after)
    if after.tzinfo is None:
        raise ValueError("Expected a time zone on the collection boundary")
    prompts = {publisher_digest(f, key): task_text(f, key, prompt) for f, key, prompt in rows}
    prefixes = _guides(args.guides, settings, subject, drafts)
    interventions = {value.strip() for value in prefixes.values()}
    blocks: dict[str, Block] = {}
    for study in sample["studies"]:
        family = study["benchmark"]
        draft = drafts[family]
        prefix = prefixes[family]
        pairs = study["pairs"]
        for offset in range(0, len(pairs), PAIRS_PER_WINDOW):
            window = f"{len(blocks) + 1:04d}"
            schedule = []
            bodies = []
            for index in range(offset, min(offset + PAIRS_PER_WINDOW, len(pairs))):
                identity = pairs[index]["publisher_id_sha256"]
                task = prompts[identity]
                if any(guide_text in task for guide_text in interventions):
                    raise ValueError("Guidance present in baseline")
                for arm in ARMS if study["first"][index] == ARMS[0] else ARMS[::-1]:
                    text = task if arm == "default" else prefix + "\n\n" + task
                    body = encode({**settings, "messages": [{"role": "user", "content": text}]})
                    bodies.append(body)
                    schedule.append(
                        dict(
                            position=len(bodies),
                            task_id=identity,
                            pair=index + 1,
                            condition=arm,
                            request_sha256=sha256(body),
                        )
                    )
            plan = dict(
                schema_version=1,
                scope="publisher_delivery",
                benchmark=family,
                window=window,
                batch_sha256=batch,
                protocol_sha256=draft["plan_sha256"],
                after=after.isoformat(),
                options=settings,
                available_tools=[],
                schedule=schedule,
            )
            blocks[window] = (plan, bodies)
    return blocks, History(set(), set(), subject["profile_revision"], after), drafts


def _inventory(folder: Path, blocks: dict[str, Block]) -> None:
    if {entry.name for entry in folder.iterdir()} != {"study.json", *blocks}:
        raise ValueError("Unexpected window inventory")
    for key, (_, bodies) in blocks.items():
        expected = {"plan.json"} | {f"{i:03}.request.json" for i in range(1, len(bodies) + 1)}
        if {entry.name for entry in checked_path(folder / key).iterdir()} != expected:
            raise ValueError("Unexpected request inventory")


def _check_graders(
    args: argparse.Namespace, drafts: dict[str, dict[str, Any]], *, library_check: bool, evalplus: bool
) -> None:
    """Registration requires the pinned grader checks for every family in this draw."""
    enrolling = args.enrollment is not None
    if (
        not library_check
        and libraries.FAMILY in drafts
        and (enrolling or drafts[libraries.FAMILY]["grader_sha256"] == libraries.grader_sha256())
    ):
        raise ValueError("Missing controls for reviewed BigCodeBench grader")
    if args.require_evalplus_grader or evalplus or (enrolling and drafts.keys() & python_grader.FAMILIES):
        python_grader.check_grader(drafts, args.evalplus)
    if (
        args.require_reasoning_grader
        or args.action == "score-reasoning"
        or (enrolling and drafts.keys() & grader.FAMILIES)
    ):
        grader.check_grader(drafts)
    if args.require_ifeval_grader or args.action == "score-ifeval" or (enrolling and "ifeval" in drafts):
        writing.check_grader(drafts)
        if args.ifeval_tokenizers is None:
            raise ValueError("Missing IFEval tokenizer tables")
        if args.action != "score-ifeval":
            writing.replay(args.ifeval, args.ifeval_tokenizers, args.ifeval_python, [])


def execute(args: argparse.Namespace) -> dict[str, Any]:
    """Verify the complete batch before replaying a separately pinned grading decision."""
    scoring = args.action.startswith("score-")
    capture = args.action.startswith("grade-")
    evalplus = args.action in {"grade-evalplus", "score-evalplus"}
    control = args.action == "control-bigcodebench"
    library_grade = args.action in {"grade-bigcodebench", "score-bigcodebench"}
    library_check = control or library_grade or args.bigcodebench_evidence is not None
    expected, output = args.records_sha256, args.outcomes
    directory = checked_path(args.directory)
    if (
        directory.is_relative_to(ROOT)
        or (args.enrollment is not None and args.action != "verify")
        or (control or args.action == "freeze") != (args.study_sha256 is None)
        or (args.action == "audit" or scoring or capture) != (args.responses is not None)
        or (scoring or capture) != (expected is not None)
        or (args.action == "grade-evalplus") != (args.evalplus_runtime is not None)
        or (control or capture) != (args.grade_windows is not None)
        or (control or args.action == "grade-bigcodebench") != (args.bigcodebench_runtime is not None)
        or library_check != (args.bigcodebench_evidence is not None)
        or library_check != (args.bigcodebench_assets is not None)
        or evalplus != (args.evalplus_grades is not None)
        or (output is not None and not scoring)
    ):
        raise ValueError("Invalid mode or private directory")
    blocks, history, drafts = prepare(args)
    if control and directory.exists():
        raise ValueError("Qualify controls before freezing the requests")
    _check_graders(args, drafts, library_check=library_check, evalplus=evalplus)
    count = sum(len(bodies) for _, bodies in blocks.values())
    report: dict[str, Any] = dict(
        blocks=len(blocks), requests=count, pairs=count // 2, confirmation_tasks=0, server_reset_verified=False
    )
    if library_check:
        report["bigcodebench_scope"] = "complete_restricted_libraries"
        session = libraries.prepare(args, blocks, drafts)
        if control:
            report.update(session.controls(args.grade_windows, args.bigcodebench_runtime))
            return report
        report.update(session.controls())
    if args.action == "freeze":
        report.update(freeze(directory, blocks))
        return report
    _inventory(directory, blocks)
    verify(directory, blocks, args.study_sha256, check_bodies=args.action == "verify")
    report["study_sha256"] = args.study_sha256
    registration = check_enrollments(drafts, args.study_sha256, required=args.enrollment == "require")
    if args.action == "verify":
        if args.enrollment:
            report.update(registration)
        return report
    result, audited = audit_windows(directory, args.responses, blocks, history, include_identities=True)
    report["records_sha256"] = sha256(encode(result["blocks"]))
    if not (scoring or capture):
        return report
    if report["records_sha256"] != expected:
        raise ValueError("Records changed since the audit")
    if library_grade:
        scope = "bigcodebench_replay"
        scores, outcomes = libraries.run(session, args, audited, drafts[libraries.FAMILY])
    elif evalplus:
        scope = "evalplus_replay"
        scores, outcomes = python_grader.run(args, blocks, audited, drafts)
    elif args.action == "score-ifeval":
        scope = "ifeval_replay"
        scores, outcomes = writing.score(
            args.ifeval, args.ifeval_tokenizers, args.ifeval_python, args.responses, blocks, audited, drafts
        )
    else:
        scope = "reasoning_replay"
        scores, outcomes = grader.score(args.reasoning, args.responses, blocks, audited, drafts)
    if capture:
        report.update(scores)
        return report
    # The complete audit is shared. Each reviewed study must own disjoint runs.
    for family, study in outcomes.items():
        windows = [result["blocks"][key] for key, (plan, _) in blocks.items() if plan["benchmark"] == family]
        runs = [window["records_sha256"] for window in windows]
        identities = [window["ids_sha256"] for window in windows]
        study.update(
            study_sha256=args.study_sha256,
            batch_records_sha256=expected,
            window_records_sha256=runs,
            window_ids_sha256=identities,
            records_sha256=window_digest(runs, identities, len(study["pairs"])),
        )
    payload = encode(dict(scope=scope, study_sha256=args.study_sha256, records_sha256=expected, studies=outcomes))
    if output is not None:
        path = checked_path(output)
        if any(path.is_relative_to(base) for base in (ROOT, directory, checked_path(args.responses))):
            raise ValueError("Keep outcomes separate from source and run evidence")
        with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
            stream.write(payload)
    report.update(
        scores=scores,
        outcomes_sha256=sha256(payload),
        unscored_pairs={f: len(d["pairs"]) for f, d in drafts.items() if f not in scores},
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "action",
        choices=(
            "freeze",
            "verify",
            "audit",
            "score-reasoning",
            "score-ifeval",
            "grade-evalplus",
            "score-evalplus",
            "control-bigcodebench",
            "grade-bigcodebench",
            "score-bigcodebench",
        ),
    )
    audit.add_publisher_inputs(parser)
    parser.add_argument("--withhold", type=Path)
    parser.add_argument("--plan", type=Path, required=True, help="Draw plan")
    parser.add_argument("--check", type=Path, required=True, help="Frozen draw")
    parser.add_argument("--manifest", type=Path, action="append", required=True, help="Repeat for every drawn suite")
    parser.add_argument("--expect-batch", required=True, help="Reviewed digest of draw and drafts")
    parser.add_argument("--subject", type=Path, required=True, help="Private model and profile revision JSON")
    parser.add_argument("--guides", type=Path, required=True, help="Directory with one <benchmark>.md per suite")
    parser.add_argument("--after", required=True, help="Exclusive lower bound on collection time, with UTC offset")
    parser.add_argument("--directory", type=Path, required=True, help="Private requests outside this checkout")
    parser.add_argument(
        "--enrollment",
        choices=("propose", "require"),
        help="With verify, show proposed registration digests or require a complete match to the repository registry",
    )
    parser.add_argument("--study-sha256", help="Previously recorded freeze digest for verify and audit")
    parser.add_argument("--responses", type=Path, help="Completed response windows for audit and scoring")
    parser.add_argument(
        "--require-reasoning-grader",
        action="store_true",
        help="Require this reasoning grader in the reviewed drafts before collection",
    )
    parser.add_argument(
        "--require-ifeval-grader", action="store_true", help="Qualify native strict grading before collection"
    )
    parser.add_argument("--ifeval-python", type=Path, default=Path(sys.executable), help="Isolated scorer interpreter")
    parser.add_argument("--ifeval-tokenizers", type=Path, help="Root containing tokenizers/punkt_tab/english")
    parser.add_argument(
        "--require-evalplus-grader", action="store_true", help="Check the EvalPlus grader and wheels before collection"
    )
    parser.add_argument("--evalplus-grades", type=Path, help="Private evidence directory under .venv")
    parser.add_argument("--evalplus-runtime", type=Path, help="Pinned Docker runtime, only for grade-evalplus")
    parser.add_argument("--bigcodebench-assets", type=Path, help="Local directory with pinned BigCodeBench wheels")
    parser.add_argument("--bigcodebench-evidence", type=Path, help="Verify controls in private storage under .venv")
    parser.add_argument("--bigcodebench-runtime", type=Path, help="Pinned Docker runtime for BigCodeBench capture only")
    parser.add_argument("--grade-windows", nargs="+", help="One to eight new coding window IDs to execute")
    parser.add_argument("--records-sha256", help="Digest from a previous complete audit, required to score")
    parser.add_argument("--outcomes", type=Path, help="Optional new private file for paired grades")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = execute(args)
    except (*REPORT_ERRORS, RuntimeError, subprocess.SubprocessError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Check the publisher batch, deployment, schedule and records.")
        return 1
    if args.json:
        print(encode(dict(ok=True, **report)).decode())
    else:
        print(f"{report['pairs']} pairs in {report['blocks']} windows. No confirmation credit.")
        if "controlled_pairs" in report:
            print("BigCodeBench Complete, restricted library subset.")
            print(f"Verified {report['controlled_pairs']} BigCodeBench controls. Digest {report['controls_sha256']}")
        if "study_sha256" in report:
            print(f"Study {report['study_sha256']}")
        if "enrollments" in report:
            print("Registered batch." if report["registered"] else "Proposed batch. No registrations written.")
            for plan, digest in sorted(report["enrollments"].items()):
                print(f"{plan} {digest}")
        if "graded_windows" in report:
            print(f"Captured {report['graded_responses']} responses. Score only after all windows are complete.")
        if "scores" in report:
            for name, result in report["scores"].items():
                rates = result["overall"]["percent"]
                print(f"{name} default {rates['default']}%, collection {rates['collection']}%")
            for name, size in report["unscored_pairs"].items():
                print(f"{name} unscored ({size} pairs)")
            print(f"Outcomes {report['outcomes_sha256']}")
        if "records_sha256" in report:
            print(f"Records {report['records_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
