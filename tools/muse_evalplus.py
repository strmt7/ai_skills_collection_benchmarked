"""Freeze and grade paired Muse requests on the public EvalPlus development cohort. No model transport."""

from __future__ import annotations

import argparse
import json
import subprocess
import tarfile
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

import package_skills
from _confirmation import development_tasks
from _evalplus_extraction import EXTRACTOR, PARSERS, extract
from _evalplus_pilot import (
    COHORT_SIZE,
    DATASETS,
    IMAGE,
    ROOT,
    TRANSFER_MEMORY_BYTES,
    WHEELS,
    WORKER,
    Cohort,
    grade,
    problems,
    read_pin,
    sha256,
)
from _muse_installed import guides
from _muse_pair import ARMS, MAX_TOKENS, compare, completion, encode, options, read_model, save
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path
from evalplus_pilot import historical_guide, outcome, require_digest

SKILL = "zmb-uzh-omero-docker-extended-third-party-ecc-v1-10-0-skills-python-patterns-skill-md"
TRANSFER_SOURCE = "1a775a53cca98aad1520cf370e5a2e2a6c0d44fd"
TRANSFER_MANIFEST = "262a8a5c16e00b389b0c81e46eb4abfdf6363281af6ca50bb1d514900da27b2f"
REVISED_SOURCE = "c7c9085720717f29214dfbb47d21c15985a1d6b0"
REVISED_MANIFEST = "d2cce4425b74aba1a43bf29e2ae0a8d801083befbde9edfdf398f920640875d9"
PILOT_SCOPE = "public_exposed_development"
TRANSFER_SCOPE = "installed_python_development"
PREFIX = (
    "Implement the requested Python function in a complete module, including necessary imports. "
    "Return only Python source, without markdown or explanation.\n\n"
)


def request(prompt: str, guide: str, settings: dict[str, Any]) -> bytes:
    """One user message per call. Only the treatment prepends the published guide."""
    content = (guide + "\n\n" if guide else "") + PREFIX + prompt
    return encode({**settings, "messages": [{"role": "user", "content": content}]})


def campaign(tasks: dict[str, Any], source: str, guide: bytes, model: str) -> tuple[dict[str, Any], list[bytes]]:
    """Alternate the leading condition within each dataset, keeping both calls adjacent."""
    settings = options(model)
    if not guide.strip():
        raise ValueError("Missing intervention")
    positions: Counter[str] = Counter()
    schedule = []
    requests = []
    for task, row in tasks.items():
        dataset = task.split("/")[0]
        if dataset not in ("HumanEval", "Mbpp") or row["task_id"] != task:
            raise ValueError("Unexpected task")
        order = ARMS[::-1] if (positions[dataset] + int(dataset == "Mbpp")) % 2 else ARMS
        positions[dataset] += 1
        for arm in order:
            raw = request(row["prompt"], guide.decode() if arm == "collection" else "", settings)
            requests.append(raw)
            schedule.append(
                {"position": len(requests), "task_id": task, "condition": arm, "request_sha256": sha256(raw)}
            )
    if positions != {"HumanEval": COHORT_SIZE, "Mbpp": COHORT_SIZE}:
        raise ValueError("Incomplete public development cohort")
    plan = {
        "schema_version": 1,
        "scope": PILOT_SCOPE,
        "source": source,
        "skill": SKILL,
        "guide_sha256": sha256(guide),
        "options": settings,
        "primary": "publisher_extracted_base_and_plus",
        "secondary": "raw_base_and_plus",
        "available_tools": [],
        "datasets": DATASETS,
        "image": IMAGE,
        "wheels": WHEELS | PARSERS,
        "workers": {path.name: sha256(path.read_bytes()) for path in (WORKER, EXTRACTOR)},
        "schedule": schedule,
    }
    return plan, requests


def installed_guide(cohort: Cohort = Cohort.TRANSFER) -> bytes:
    """Rebuild and verify the frozen single-guide installation independently of the working tree."""
    source, manifest = {
        Cohort.TRANSFER: (TRANSFER_SOURCE, TRANSFER_MANIFEST),
        Cohort.REVISED: (REVISED_SOURCE, REVISED_MANIFEST),
    }[cohort]
    with tempfile.TemporaryDirectory() as tmp:
        package, installed = Path(tmp) / "python.zip", Path(tmp) / "python"
        package_skills.assemble(ROOT, source, [SKILL], package, maintained=True)
        package_skills.extract(package, installed)
        (guide,) = guides(package, installed, ROOT, manifest).values()
        return guide.delivery().encode()


def transfer_tasks(assets: Path, cohort: Cohort = Cohort.TRANSFER) -> dict[str, Any]:
    """Bind the selected and preceding rank windows to the original development assignments."""
    registered = development_tasks()
    prompts: set[str] = set()
    for group in Cohort:
        selected = problems(assets, cohort=group)
        for name in ("HumanEval", "Mbpp"):
            ordered = [key for key in selected if key.startswith(name + "/")]
            if len(ordered) != COHORT_SIZE or ordered != registered[name.lower()][group.window]:
                raise ValueError("Unexpected transfer allocation")
        for task in selected.values():
            if task["prompt"] in prompts:
                raise ValueError("Repeated development prompt")
            prompts.add(task["prompt"])
        if group is cohort:
            return selected
    raise ValueError("Unknown development cohort")


def prepare(
    assets: Path, source: str, model: str, followup: bool
) -> tuple[dict[str, Any], list[bytes], dict[str, Any]]:
    if followup:
        if source != TRANSFER_SOURCE:
            raise ValueError("Unexpected transfer revision")
        guide = installed_guide()
        tasks = transfer_tasks(assets)
    else:
        guide = historical_guide({"source": source, "skill": SKILL})
        tasks = problems(assets)
    plan, requests = campaign(tasks, source, guide, model)
    if followup:
        plan.update(
            scope=TRANSFER_SCOPE, manifest_sha256=TRANSFER_MANIFEST, evaluator_memory_bytes=TRANSFER_MEMORY_BYTES
        )
    return plan, requests, tasks


def freeze(assets: Path, source: str, directory: Path, model: str, *, followup: bool = False) -> dict[str, Any]:
    """Write all requests before the first generation, without sending or revealing their contents."""
    for name, digest in (WHEELS | PARSERS).items():
        read_pin(assets / name, digest)
    plan, requests, _ = prepare(assets, source, model, followup)
    return save(plan, requests, directory)


def verify_plan(assets: Path, directory: Path, digest: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Rebuild the plan from its source commit and each request from the original public prompt."""
    folder = checked_path(directory)
    raw = read_pin(checked_path(folder / "plan.json"), digest)
    plan = strict_json(raw)
    # Reject inconsistent study metadata before choosing a source reader.
    followup = plan["scope"] == TRANSFER_SCOPE
    if followup:
        if (
            plan.get("manifest_sha256") != TRANSFER_MANIFEST
            or plan.get("evaluator_memory_bytes") != TRANSFER_MEMORY_BYTES
        ):
            raise ValueError("Invalid transfer configuration")
    elif plan["scope"] != PILOT_SCOPE or "manifest_sha256" in plan or "evaluator_memory_bytes" in plan:
        raise ValueError("Invalid pilot configuration")
    expected, requests, tasks = prepare(assets, plan["source"], plan["options"]["model"], followup)
    if encode(expected) != raw:
        raise ValueError("Plan differs from the declared study")
    for position, body in enumerate(requests, 1):
        read_pin(checked_path(folder / f"{position:03d}.request.json"), sha256(body))
    return plan, tasks


def grade_reply(
    assets: Path, runtime: Path, output: Path, task: str, reply: bytes, *, cohort: Cohort = Cohort.PILOT
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Apply identical delivery rules in both conditions. Never select the better of two scores."""
    extracted = output / "extraction"
    records = extract(assets, runtime, extracted, [{"task_id": task, "solution": reply.decode()}], cohort=cohort)
    cleaned = read_pin(extracted / "01.py", records[0]["solution_sha256"])
    raw = grade(assets, runtime, output / "raw", task, reply, cohort=cohort)
    published = raw if reply == cleaned else grade(assets, runtime, output / "extracted", task, cleaned, cohort=cohort)
    return raw, published


def audited_transcripts(args: argparse.Namespace, plan: dict[str, Any]) -> dict[int, str]:
    """Withhold transfer grading until the entire serial run matches the predeclared study."""
    if plan["scope"] != TRANSFER_SCOPE:
        if args.responses is not None:
            raise ValueError("Unexpected transfer records for the original study")
        return {}
    if args.responses is None:
        raise ValueError("All transfer responses are required")
    from audit_muse_isolation import verify_responses

    report, hashes = verify_responses("python-transfer", args.assets, args.directory, args.responses)
    if report["plan_sha256"] != sha256(encode(plan)) or set(hashes) != set(range(1, len(plan["schedule"]) + 1)):
        raise ValueError("Incomplete or unrelated response set")
    return hashes


def check_submission(output: Path, record: dict[str, Any], transcript: bytes) -> None:
    """Bind the two publisher results to the audited answer and its actual extraction."""
    reply, metadata = completion(transcript)
    if any(record[key] != value for key, value in metadata.items()):
        raise ValueError("Completion metadata mismatch")
    original, edited = record["raw"], record["extracted"]
    cleaned = read_pin(checked_path(output / "extraction/01.py"), edited["solution_sha256"])
    if original["solution_sha256"] != sha256(reply):
        raise ValueError("Raw submission mismatch")
    for path, evidence in (("raw", original), ("raw" if reply == cleaned else "extracted", edited)):
        with checked_path(output / path / "grade.json").open("rb") as stream:
            raw = stream.read(8193)
        if len(raw) > 8192:
            raise ValueError("Excessive native evidence")
        expected = strict_json(raw)
        if encode(expected) != encode(evidence):
            raise ValueError("Native evidence mismatch")


def grade_slot(args: argparse.Namespace, plan: dict[str, Any], audited: dict[int, str] | None = None) -> dict[str, Any]:
    if not 1 <= args.position <= len(plan["schedule"]):
        raise ValueError("Position outside schedule")
    slot = plan["schedule"][args.position - 1]
    if slot["request_sha256"] != args.request_sha256:
        raise ValueError("Sent request differs from assignment")
    if plan["scope"] == TRANSFER_SCOPE and (not audited or args.response_sha256 != audited[args.position]):
        raise ValueError("Unaudited transfer response")
    reply, metadata = completion(read_pin(checked_path(args.response), args.response_sha256))
    output = checked_path(args.results / f"{args.position:03d}")
    if not output.is_relative_to(ROOT / ".venv"):
        raise ValueError("Use a private grading directory")
    output.mkdir(parents=True)
    cohort = Cohort.PILOT
    if plan["scope"] == TRANSFER_SCOPE:
        cohort = Cohort.REVISED if plan["source"] == REVISED_SOURCE else Cohort.TRANSFER
    raw, published = grade_reply(args.assets, args.runtime, output, slot["task_id"], reply, cohort=cohort)
    record = {"plan_sha256": args.plan_sha256, **slot, **metadata, "raw": raw, "extracted": published}
    data = encode(record)
    (output / "receipt.json").write_bytes(data)
    return {"position": args.position, "receipt_sha256": sha256(data)}


def grade_transfer(args: argparse.Namespace, plan: dict[str, Any], audited: dict[int, str]) -> dict[str, Any]:
    """Reuse one complete audit for a serial batch. Each grade reads the pinned response again."""
    if plan["scope"] != TRANSFER_SCOPE or set(audited) != set(range(1, len(plan["schedule"]) + 1)):
        raise ValueError("Incomplete transfer audit")
    root = checked_path(args.results)
    if not root.is_relative_to(ROOT / ".venv"):
        raise ValueError("Use a private grading directory")
    root.mkdir(parents=True)
    index: dict[str, str] = {}
    for slot in plan["schedule"]:
        n = slot["position"]
        item = argparse.Namespace(
            **vars(args),
            position=n,
            response=args.responses / f"{n:03d}.response.json",
            response_sha256=audited[n],
            request_sha256=slot["request_sha256"],
        )
        result = grade_slot(item, plan, audited)
        index[str(n)] = result["receipt_sha256"]
    body = encode(index)
    with (root / "receipts.json").open("xb") as stream:
        stream.write(body)
    return {"graded": len(index), "receipts_sha256": sha256(body)}


def scores(record: dict[str, Any], task: dict[str, Any]) -> dict[str, bool]:
    """Check both worker reports before reading any component pass."""
    common = {
        key: record[key]
        for key in (
            "position",
            "request_sha256",
            "transcript_sha256",
            "finish_reason",
            "prompt_tokens",
            "generated_tokens",
        )
    }
    result = {}
    for kind in ("extracted", "raw"):
        evidence = record[kind]
        if evidence["worker_sha256"] != sha256(WORKER.read_bytes()):
            raise ValueError("Unexpected publisher worker")
        require_digest(evidence["packet_sha256"])
        data = {key: evidence[key] for key in ("solution_sha256", "native_sha256", "result")}
        extended = outcome({"status": "completed", **common, **data}, task)
        result[kind] = extended is True
        result[kind + "_base"] = data["result"]["base"] == "pass"
    return result


def summarize(plan: dict[str, Any], tasks: dict[str, Any], hits: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """Preserve all scheduled rows. Never mix unpaired successes into an accuracy comparison."""
    expected = {(task, arm) for task in tasks for arm in ARMS}
    assigned = [(slot["task_id"], slot["condition"]) for slot in plan["schedule"]]
    if not tasks or len(assigned) != len(expected) or set(assigned) != expected:
        raise ValueError("Expected exactly one pair per task")
    digest = sha256(encode(plan))
    seen: set[str] = set()
    datasets: dict[str, Any] = {}
    for dataset in ("HumanEval", "Mbpp"):
        costs = {arm: Counter(assigned=0, measured=0, truncated=0, prompt_tokens=0, generated_tokens=0) for arm in ARMS}
        pairs: dict[str, dict[str, dict[str, bool]]] = {}
        for slot in plan["schedule"]:
            task_id, arm, n = slot["task_id"], slot["condition"], slot["position"]
            if task_id.split("/")[0] != dataset:
                continue
            pair = pairs.setdefault(task_id, {})
            counts = costs[arm]
            counts["assigned"] += 1
            if n not in hits:
                continue
            item = hits[n]
            if (
                any(item[key] != value for key, value in slot.items())
                or type(item["position"]) is not int
                or item["plan_sha256"] != digest
                or item["model"] != plan["options"]["model"]
                or item["transcript_sha256"] in seen
                or item["generated_tokens"] > MAX_TOKENS
            ):
                raise ValueError("Mismatched or reused response evidence")
            pair[arm] = scores(item, tasks[task_id])
            seen.add(item["transcript_sha256"])
            counts["measured"] += 1
            counts["truncated"] += item["finish_reason"] == "length"
            for key in ("prompt_tokens", "generated_tokens"):
                counts[key] += item[key]
        datasets[dataset] = {
            "arms": costs,
            "metrics": {
                k: compare(list(pairs.values()), k) for k in ("extracted", "extracted_base", "raw", "raw_base")
            },
        }
    if len(seen) != len(hits):
        raise ValueError("Unassigned evidence")
    report = {
        "scope": plan["scope"],
        "model": "Muse",
        "plan_sha256": digest,
        "complete": len(seen) == len(plan["schedule"]),
        "datasets": datasets,
    }

    if plan["scope"] == TRANSFER_SCOPE:
        report["advance_to_larger_development_study"] = advances(report)
    return report


def advances(report: dict[str, Any]) -> bool:
    """Screen only complete paired studies. Require a net primary gain without a raw regression in either dataset."""
    rows = [report["datasets"][key]["metrics"] for key in ("HumanEval", "Mbpp")]
    if not report["complete"] or any(
        row[kind]["measured_pairs"] != COHORT_SIZE or row[kind]["losses"] > row[kind]["wins"]
        for row in rows
        for kind in ("extracted", "raw")
    ):
        return False
    return any(row["extracted"]["wins"] > row["extracted"]["losses"] for row in rows)


def scorecard(report: dict[str, Any]) -> str:
    """Render a public-safe, two-condition Markdown table without task content or model text."""
    status = "Complete" if report["complete"] else "Partial"
    lines = [
        f"## Muse · {status} development sample",
        "",
        "One attempt per condition. Rates use matched tasks only. Plus requires both test sets.",
        "",
        "| Benchmark | Delivery | Pairs | Without skills | With skill | Change (pp) | Wins / losses / ties |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for key, dataset in report["datasets"].items():
        name = "MBPP" if key == "Mbpp" else "HumanEval"
        for kind, row in dataset["metrics"].items():
            suite = name if kind.endswith("_base") else name + "+"
            delivery = "Extracted" if kind.startswith("extracted") else "Raw"
            n = row["measured_pairs"]
            pair_count = f"{n}/{n + row['unresolved']}"
            rates = [f"{row[arm]}/{n} ({row['percent'][arm]:.2f}%)" if n else "Pending" for arm in ARMS]
            delta = f"{row['delta_pp']:+.2f}" if n else "—"
            changes = f"{row['wins']} / {row['losses']} / {row['ties']}"
            lines.append(f"| {suite} | {delivery} | {pair_count} | {rates[0]} | {rates[1]} | {delta} | {changes} |")
    lines.extend(
        [
            "",
            "Base and extended rows reuse answers. No pooled score or claim about other tasks.",
            "",
            f"Plan `{report['plan_sha256']}`",
        ]
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--directory", required=True, type=Path, help="Private frozen request directory")
    modes = parser.add_subparsers(dest="action", required=True)
    prepare = modes.add_parser("freeze")
    prepare.add_argument("--model-file", type=Path, required=True, help="Private file with the approved model ID")
    prepare.add_argument(
        "--installed-transfer",
        action="store_true",
        help="Use the frozen installed entrypoint on the second rank window",
    )
    prepare.add_argument("--source", required=True, help="Published skill commit")
    for action in ("grade", "grade-transfer", "summarize"):
        mode = modes.add_parser(action)
        mode.add_argument("--plan-sha256", required=True)
        mode.add_argument(
            "--responses",
            type=Path,
            required=action == "grade-transfer",
            help="Complete private run including readiness, required for installed transfer",
        )
        mode.add_argument("--results", required=True, type=Path)
        if action in ("grade", "grade-transfer"):
            mode.add_argument("--runtime", required=True, type=Path)
        if action == "grade":
            mode.add_argument("--position", type=int, required=True)
            mode.add_argument("--response", required=True, type=Path)
            mode.add_argument("--response-sha256", required=True)
            mode.add_argument("--request-sha256", required=True)
        elif action == "summarize":
            mode.add_argument("--markdown", action="store_true", help="Render the aggregate scorecard")
            mode.add_argument(
                "--receipts", required=True, type=Path, help="JSON object mapping positions to receipt hashes"
            )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.action == "freeze":
            result = freeze(
                args.assets, args.source, args.directory, read_model(args.model_file), followup=args.installed_transfer
            )
        else:
            plan, tasks = verify_plan(args.assets, args.directory, args.plan_sha256)
            audited = audited_transcripts(args, plan)
            if args.action == "grade-transfer":
                result = grade_transfer(args, plan, audited)
            elif args.action == "grade":
                result = grade_slot(args, plan, audited)
            else:
                with checked_path(args.receipts).open("rb") as stream:
                    data = stream.read(8193)
                if len(data) > 8192:
                    raise ValueError("Receipt index too large")
                hashes = strict_json(data)
                if not isinstance(hashes, dict) or not set(hashes) <= {str(r["position"]) for r in plan["schedule"]}:
                    raise ValueError("Unexpected receipt positions")
                hits = {
                    int(n): strict_json(read_pin(checked_path(args.results / f"{int(n):03d}/receipt.json"), digest))
                    for n, digest in hashes.items()
                }
                if audited:
                    for n, record in hits.items():
                        transcript = read_pin(checked_path(args.responses / f"{n:03d}.response.json"), audited[n])
                        check_submission(args.results / f"{n:03d}", record, transcript)
                result = summarize(plan, tasks, hits)
                if args.markdown:
                    print(scorecard(result))
                    return 0
    except (*REPORT_ERRORS, RuntimeError, subprocess.SubprocessError, tarfile.TarError):
        print(json.dumps({"ok": False, "error": f"Muse EvalPlus {args.action} failed"}))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
