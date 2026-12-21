"""Reconcile a complete public TestEval final-message schedule without scoring it."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from _windows_appcontainer import checked_path
from collect_testeval_reply import observe_completed_reply
from collect_testeval_submission import ROOT, load_profile, object_from
from grade_testeval_submission import is_digest, sha256
from select_testeval_tasks import CONDITIONS
from validate_testeval_calibration import read_evidence

FAILURES = {"not_started", "setup_failed", "timed_out", "interrupted", "client_failed"}
TASK_FIELDS = {"prompt_sha256", "task_plan_sha256"}


def pinned(path: Path, digest: str) -> dict[str, Any]:
    """Read an immutable controller record against an independently supplied digest."""
    raw = read_evidence(checked_path(path))
    if sha256(raw) != digest:
        raise ValueError(f"Digest mismatch for {path.name}")
    return object_from(raw)


def audit(root: Path, design_sha256: str, ledger_sha256: str) -> dict[str, Any]:
    """Compare every declared attempt to its planned position, including unsuccessful attempts."""
    root = checked_path(root)
    if not root.is_relative_to(ROOT / ".venv"):
        raise ValueError("Use controller-owned evidence under .venv")
    _, profile, selection = load_profile()
    design = pinned(root / "design.json", design_sha256)
    ledger = pinned(root / "ledger.json", ledger_sha256)
    tasks = design.get("tasks")
    contexts = design.get("contexts")
    if (
        set(design) != {"selection_sha256", "configuration_sha256", "tasks", "contexts"}
        or design["selection_sha256"] != profile["selection_sha256"]
        or not is_digest(design["configuration_sha256"])
        or not isinstance(contexts, dict)
        or set(contexts) != set(CONDITIONS)
        or not all(is_digest(h) for h in contexts.values())
        or len(set(contexts.values())) != len(CONDITIONS)
        or not isinstance(tasks, dict)
        or set(tasks) != {str(row["task_num"]) for row in selection["selected"]}
        or any(
            not isinstance(t, dict) or set(t) != TASK_FIELDS or not all(map(is_digest, t.values()))
            for t in tasks.values()
        )
        or any(len({t[field] for t in tasks.values()}) != len(tasks) for field in TASK_FIELDS)
    ):
        raise ValueError("Invalid TestEval design or repeated task or condition identity")
    rows = ledger.get("attempts")
    if (
        set(ledger) != {"design_sha256", "attempts"}
        or ledger["design_sha256"] != design_sha256
        or not isinstance(rows, list)
        or len(rows) != selection["planned_attempts"]
    ):
        raise ValueError("Expected the complete scheduled ledger for this design")

    schedule = ((t["task_num"], arm) for t in selection["selected"] for arm in t["condition_order"])
    threads: set[str] = set()
    executions: set[str] = set()
    outcomes = []
    for position, ((task, arm), row) in enumerate(zip(schedule, rows, strict=True), 1):
        expected = {
            "task_id": task,
            "condition": arm,
            "context_sha256": contexts[arm],
            "configuration_sha256": design["configuration_sha256"],
            **tasks[str(task)],
        }
        if (
            not isinstance(row, dict)
            or set(row) != set(expected) | {"status", "transcript_sha256"}
            or type(row["task_id"]) is not int
            or any(row[k] != v for k, v in expected.items())
            or not isinstance(row["status"], str)
        ):
            raise ValueError(f"Assignment differs at position {position}")
        status = row["status"]
        if status == "completed":
            label = f"{position:02d}"
            executions.add(label)
            _, evidence = observe_completed_reply(checked_path(root / "executions" / label), expected["prompt_sha256"])
            if evidence["native_transcript_sha256"] != row["transcript_sha256"]:
                raise ValueError(f"Transcript differs at position {position}")
            thread = evidence.get("native_thread_sha256")
            if not thread or thread in threads:
                raise ValueError(f"Missing or reused native thread at position {position}")
            threads.add(thread)
            status = evidence["reply_status"]
        elif status not in FAILURES or row["transcript_sha256"] is not None:
            raise ValueError(f"Invalid unsuccessful attempt at position {position}")
        outcomes.append({"position": position, "task_id": task, "condition": arm, "status": status})
    directory = checked_path(root / "executions")
    if {p.name for p in directory.iterdir()} != executions:
        raise ValueError("Unexpected or missing completed execution directories")
    return {
        "scope": "testeval_final_message_assignment_consistency",
        "execution_admitted": False,
        "design_sha256": design_sha256,
        "ledger_sha256": ledger_sha256,
        "planned_attempts": len(rows),
        "completed_turns": len(threads),
        "status_counts": dict(Counter(r["status"] for r in outcomes)),
        "slots": outcomes,
    }


def build_parser() -> argparse.ArgumentParser:
    """Define the evidence directory and frozen input digests."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--design-sha256", required=True)
    parser.add_argument("--ledger-sha256", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Emit the assignment audit as JSON without running a model or grader."""
    args = build_parser().parse_args(argv)
    try:
        result = audit(args.root, args.design_sha256, args.ledger_sha256)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
        print(json.dumps({"ok": False, "error": str(error)}))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
