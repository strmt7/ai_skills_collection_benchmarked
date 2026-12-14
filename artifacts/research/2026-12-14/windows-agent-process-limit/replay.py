"""Replay the preserved native Black comparison using the repository's grader verifier."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repository", type=Path, default=Path.cwd(), help="Collection checkout with the recorded verifier"
    )
    args = parser.parse_args()
    root = args.repository.resolve(strict=True)
    evidence = Path(__file__).resolve().parent
    records = json.loads((evidence / "observations.json").read_bytes())
    for name, expected in records["replay_sources_sha256"].items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Native replay source differs from the study at {name}")
    sys.path.insert(0, str(root / "tools"))
    from _windows_trial_process import verify_active_process_limit_observation
    from verify_swe_skills_bench_pytest_result import verify_result

    inventory = (evidence / "inventory.json").read_bytes()
    if hashlib.sha256(inventory).hexdigest() != records["inventory_sha256"]:
        raise ValueError("Frozen publisher case inventory differs")
    threshold = json.loads(inventory)["min_pass_rate"]
    if records["suite"]["min_pass_rate"] != threshold:
        raise ValueError("Recorded threshold differs from the frozen publisher inventory")
    data_file = evidence / "native-evidence.zip"
    if hashlib.sha256(data_file.read_bytes()).hexdigest() != records["archive_sha256"]:
        raise ValueError("Native evidence archive differs from the study")
    conditions = [row["condition"] for row in records["attempts"]]
    if (
        len(conditions) != 3
        or conditions != records["design"]["assignment_order"]
        or set(conditions) != {"default", "karpathy", "collection"}
    ):
        raise ValueError("Native evidence does not preserve the frozen assignment order")
    counts = []
    with zipfile.ZipFile(data_file) as archive:
        members = archive.infolist()
        names = {member.filename for member in members}
        if (
            len(names) != len(members)
            or names != records["evidence_sha256"].keys()
            or any(member.is_dir() or member.file_size > 512 * 1024 for member in members)
            or sum(member.file_size for member in members) > 16 * 1024**2
        ):
            raise ValueError("Native archive member admission failed")
        for name, expected in records["evidence_sha256"].items():
            if hashlib.sha256(archive.read(name)).hexdigest() != expected:
                raise ValueError(f"Native evidence changed at {name}")
        for row in records["attempts"]:
            label = row["condition"]
            process = json.loads(archive.read(f"{label}/agent-process.json"))
            verify_active_process_limit_observation(process)
            if (
                process["active_process_limit_observation"] != row["active_process_limit_observation"]
                or process["termination_reason"] != row["agent_process_termination"]
                or type(process["job_active_processes_after_cleanup"]) is not int
                or process["job_active_processes_after_cleanup"] != 0
                or process["windows_job"] is not True
                or process["assigned_before_resume"] is not True
                or process["kill_on_close"] is not True
                or process["active_process_limit"] != 32
            ):
                raise ValueError(f"The native process observation differs for {label}")
            if row["native_counts"] is None:
                if row["score"] is not None or any(name.startswith(f"{label}/grading/") for name in names):
                    raise ValueError("An incomplete condition claims a native score")
                counts.append({"condition": label, "score": None, "status": row["status"]})
                continue
            if process["termination_reason"] is not None:
                raise ValueError(f"An interrupted condition has a native score for {label}")
            prefix = f"{label}/grading"
            execution = json.loads(archive.read(f"{prefix}/execution.json"))
            checked = verify_result(
                inventory=inventory,
                console=archive.read(f"{prefix}/pytest.stdout.native"),
                junit=archive.read(f"{prefix}/pytest.xml.native"),
                publisher=archive.read(f"{prefix}/publisher-result.json"),
                exit_code=execution["exit_code"],
                timed_out=execution["timed_out"],
                submission_manifest=archive.read(f"{prefix}/submission-manifest.json"),
                handoff_result=archive.read(f"{prefix}/reconstruction.native.json"),
            )
            expected = "task_passed" if checked["score"] >= threshold else "task_failed"
            if row["status"] != expected or set(row["native_counts"]) != {
                "passed",
                "failed",
                "skipped",
                "errors",
                "total",
            }:
                raise ValueError(f"The native verdict does not match the recorded condition {label}")
            if checked["score"] != row["score"] or any(
                checked[key] != value for key, value in row["native_counts"].items()
            ):
                raise ValueError(f"The reconciled publisher result differs for {label}")
            counts.append({"condition": label, "score": checked["score"], "native_counts": row["native_counts"]})
    interruptions = sum(row["active_process_limit_observation"]["notification_observed"] for row in records["attempts"])
    if interruptions != records["active_process_limit_events"]:
        raise ValueError("The study total differs from its native process-limit observations")
    print(json.dumps({"ok": True, "active_process_limit_events": interruptions, "attempts": counts}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
