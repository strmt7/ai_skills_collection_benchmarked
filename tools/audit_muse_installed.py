"""Replay all installed-skill requests and check cross-issue isolation before grading. No inference."""

from __future__ import annotations

import argparse
import tarfile
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any

import muse_installed as study
from _muse_installed import selection
from _muse_pair import encode, pinned, read_metadata, read_model, sha256
from _swebench_editor import InvalidEdit, _edits, render
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path
from audit_muse_isolation import identifier
from report_muse_installed import PLANS


def verify_sequence(runs: Iterable[tuple[Path, int, str]]) -> dict[str, Any]:
    """Bind the second pass to the complete metadata lists already verified by each serial replay."""
    identities: set[str] = set()
    responses: set[str] = set()
    sessions: set[str] = set()
    profiles: set[str] = set()
    previous = None
    for run, count, expected in runs:
        records = [read_metadata(run / f"{i:03}.meta.json") for i in range(count + 1)]
        if count <= 0 or sha256(encode(records)) != expected:
            raise ValueError("Changed metadata")
        session = identifier(records[0]["run_id"])
        if session in sessions:
            raise ValueError("Repeated issue session")
        sessions.add(session)
        for i, meta in enumerate(records):
            raw = pinned(run / f"{i:03}.response.json", meta["response_sha256"])
            identity = identifier(strict_json(raw)["id"])
            start, end = (datetime.fromisoformat(meta[k]) for k in ("start", "end"))
            profiles.add(identifier(meta["profile_revision"]))
            if (
                identity in identities
                or meta["response_sha256"] in responses
                or meta["run_id"] != session
                or meta["position"] != i
                or start.tzinfo is None
                or end.tzinfo is None
                or start > end
                or (previous is not None and start < previous)
            ):
                raise ValueError("Reused or overlapping response")
            previous = end
            identities.add(identity)
            responses.add(meta["response_sha256"])
    if len(profiles) != 1:
        raise ValueError("Expected one shared profile revision")
    return {
        "issues": len(sessions),
        "responses": len(responses),
        "profile_revisions": 1,
        "server_reset_verified": False,
    }


def edit_status(reply: bytes, files: dict[str, str], shown: dict[str, list[str]]) -> str:
    """Explain the first rejection after collection. Never change an edit or send these checks to the model."""
    try:
        render(reply, files, shown)
    except InvalidEdit as error:
        if str(error) != "unseen_or_unchanged":
            return str(error)
        # Reuse the frozen parser. Check the original file only after the editor has rejected the submission.
        for path, old, new in _edits(reply.decode()):
            if not old:
                return "empty_search"
            if old == new:
                return "identical_replacement"
            if path not in files:
                return "absent_path"
            anchor = "\n" + old
            if not any(anchor in "\n" + part for part in shown.get(path, [])):
                return "outside_excerpt" if anchor in "\n" + files[path] else "absent_source_text"
        raise ValueError("Unexplained editor rejection") from error
    return "applicable"


def replay(run: Path, trial: study.Study, expected: str) -> tuple[list[bytes], list[str], dict[str, Any]]:
    """Verify the common transcript, dependent receipts and edit checks before testing delivery."""
    if sha256(encode(trial.plan)) != expected:
        raise ValueError("Unexpected issue plan")
    slots = trial.plan["schedule"]
    directory = run / "paired"
    answers, audit = study.repair.serial(directory, run, trial.plan, len(slots), trial.body)
    records = [read_metadata(run / f"{i:03}.meta.json") for i in range(len(slots) + 1)]
    if sha256(encode(records)) != audit["records_sha256"]:
        raise ValueError("Changed serial run")
    texts = []
    for pos, slot in enumerate(slots, 1):
        body = pinned(directory / f"{pos:03}.request.json", records[pos]["request_sha256"])
        texts.append(strict_json(body)["messages"][0]["content"])
        if slot["stage"] == "navigate":
            if slot["request_sha256"] != sha256(body):
                raise ValueError("Changed menu")
        else:
            receipt = read_metadata(run / f"{pos:03}.receipt")
            required = {
                "ok": True,
                "task": trial.plan["task"],
                "scope": trial.plan["scope"],
                "position": pos,
                "plan_sha256": expected,
                "prefix_sha256": sha256(encode(records[:pos])),
                "request_sha256": sha256(body),
            }
            if encode(receipt) != encode(required):
                raise ValueError("Unexpected prefix receipt")
    checks = {}
    steps = len(study.STAGES)
    for start in range(0, len(slots), steps):
        history = answers[start : start + steps]
        arm = slots[start]["condition"]
        final, shown, _ = trial.task.submission(arm, history)
        checks[arm] = {
            "draft": edit_status(history[1], trial.task.files, shown),
            "final": edit_status(final, trial.task.files, shown),
        }
    return answers, texts, {**audit, "edit_checks": checks}


def audit_issue(run: Path, trial: study.Study, expected: str) -> dict[str, Any]:
    """Check optional delivery and prefix receipts against the exact recorded messages."""
    answers, texts, audit = replay(run, trial, expected)
    names = {}
    for pos, (slot, text) in enumerate(zip(trial.plan["schedule"], texts, strict=True), 1):
        arm = slot["condition"]
        if slot["stage"] == "navigate":
            for guide in trial.task.menu.values():
                if (guide.description in text) != (arm == "collection"):
                    raise ValueError("Unexpected guide description")
            selected, _, _ = selection(arm, trial.task.menu, answers[pos - 1])
            names[arm] = selected.name if selected else None
        for guide in trial.task.menu.values():
            visible = slot["stage"] != "navigate" and names[arm] == guide.name
            if text.count(guide.body) != int(visible) or text.count(guide.wrapper) != int(visible):
                raise ValueError("Unexpected guide content")
    return audit


def execute(args: argparse.Namespace) -> dict[str, Any]:
    protocol, assignments, cases = study.cohort(PLANS)
    menu = study.guides(args.package, args.installed, study.publisher.ROOT, protocol["package_manifest_sha256"])
    model = read_model(args.model_file)
    runs = []
    receipts = {}
    checks = {}
    for task, expected in protocol["plans"].items():
        run = checked_path(args.sessions / task)
        archive = checked_path(args.archives / (task + ".tar.gz"))
        trial = study.build(
            task,
            cases[task],
            assignments[task]["first"],
            menu,
            protocol["package_manifest_sha256"],
            args.parquet,
            archive,
            model,
        )
        audit = audit_issue(run, trial, expected)
        receipts[task] = audit["records_sha256"]
        checks[task] = audit["edit_checks"]
        runs.append((run, len(trial.plan["schedule"]), audit["records_sha256"]))
    return {**verify_sequence(runs), "records_sha256": receipts, "edit_checks": checks}


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    for name in ("sessions", "archives", "model-file", "package", "installed", "parquet"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Missing or inconsistent collection evidence.")
        return 1
    print(
        encode({"ok": True, **result}).decode()
        if args.json
        else "Verified collection records. Server reset unverified."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
