"""Replay the source-bound TestGenEval acceptance and coverage observations."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path
from typing import Any


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path.name}")
    return value


def replay_checkpoints(archive: zipfile.ZipFile, workspace: Path, declared: dict[str, Any]) -> None:
    inventories = {}
    for mode in ("capture", "resume"):
        prefix = f"publisher-checkpoint/{mode}"
        proof = json.loads(archive.read(f"{prefix}/checkpoint.json"))
        if proof != declared[mode]:
            raise ValueError(f"Recorded checkpoint differs: {mode}")
        for filename, expected in proof["outputs"].items():
            if digest(archive.read(f"{prefix}/{filename}")) != expected:
                raise ValueError(f"Checkpoint output digest differs: {mode}/{filename}")
        database = workspace / f"{mode}.sqlite"
        database.write_bytes(archive.read(f"{prefix}/mutation.sqlite"))
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=5)) as connection:
            jobs = {row[0] for row in connection.execute("SELECT job_id FROM work_items")}
            results = {
                row[0]: row[1:]
                for row in connection.execute("SELECT job_id,worker_outcome,test_outcome,diff,output FROM work_results")
            }
        if len(jobs) != proof["total_jobs"] or len(results) != proof["completed_jobs"] or not results.keys() <= jobs:
            raise ValueError(f"Checkpoint counts differ: {mode}")
        inventories[mode] = (jobs, results)
    before_jobs, before = inventories["capture"]
    after_jobs, after = inventories["resume"]
    if (
        before_jobs != after_jobs
        or not before.keys() < after.keys()
        or not all(after[key] == value for key, value in before.items())
        or declared["resume"]["prior_completed_jobs"] != len(before)
    ):
        raise ValueError("The resumed database did not preserve the completed checkpoint prefix")


def replay(evidence: Path, publisher: Path) -> list[dict[str, Any]]:
    """Verify every retained byte and recompute each recorded publisher score."""
    record = read_object(evidence / "observations.json")
    sources = read_object(evidence / "publisher-parser-sources.json")
    if record["publisher_revision"] != sources["revision"]:
        raise ValueError("Publisher revision differs from the score record")
    scheduled = record["slots"]
    actual = [row for row in scheduled if row["status"] == "measured-acceptance-coverage"]
    if (
        len(scheduled) != record["scheduled_slots"]
        or [row["slot_index"] for row in scheduled] != list(range(len(scheduled)))
        or len(actual) != record["measured_acceptance_coverage_rows"]
    ):
        raise ValueError("The scheduled and measured observation counts differ")
    with tempfile.TemporaryDirectory(prefix="testgeneval-budget-replay-") as directory:
        workspace = Path(directory)
        package = workspace / "swebench_docker"
        package.mkdir()
        for name in ("__init__.py", "constants.py", "swebench_utils.py"):
            relative = "swebench_docker/" + name
            raw = (publisher / relative).read_bytes()
            if digest(raw) != sources["files"][relative]["sha256"]:
                raise ValueError(f"Publisher parser source differs: {name}")
            (package / name).write_bytes(raw)
        sys.path.insert(0, str(workspace))
        try:
            from swebench_docker.swebench_utils import get_eval_report, get_logs_eval

            with zipfile.ZipFile(evidence / "evidence.zip") as archive:
                manifest = record["evidence_member_sha256"]
                names = archive.namelist()
                if len(names) != len(manifest) or set(names) != set(manifest):
                    raise ValueError("The evidence member roster differs from the manifest")
                for name, expected in manifest.items():
                    member = archive.getinfo(name)
                    if member.file_size > 2 * 1024**2 or digest(archive.read(member)) != expected:
                        raise ValueError(f"Evidence bytes differ: {name}")
                if manifest["controls/acceptance.eval.log"] != record["publisher_calibration_log_sha256"]:
                    raise ValueError("Calibration log binding differs")
                replay_checkpoints(archive, workspace, record["real_publisher_checkpoint"])
                replayed = []
                for entry in actual:
                    condition = entry["condition"]
                    budget = entry["max_generated_tokens"]
                    name = f"budget-{budget}/{condition}/publisher.eval.log"
                    if condition not in {"B0", "BK", "BC"} or budget not in {4096, 8192} or name != entry["native_log"]:
                        raise ValueError(f"Unexpected measured slot: {entry['slot_index']}")
                    if manifest[name] != entry["native_log_sha256"]:
                        raise ValueError(f"Slot log binding differs: {entry['slot_index']}")
                    path = workspace / "publisher.eval.log"
                    path.write_bytes(archive.read(name))
                    parsed = get_logs_eval(path.as_posix())
                    if set(parsed) != {"full"} or {len(values) for values in parsed["full"].values()} != {1}:
                        raise ValueError(f"Expected one publisher score: {entry['slot_index']}")
                    row = {key: values[0] for key, values in parsed["full"].items()}
                    report = get_eval_report(parsed, {"task": {"baseline_covs": {}}}, "task")
                    if row != entry["native_score"] or report != entry["publisher_summary"]:
                        raise ValueError(f"Publisher result differs: {entry['slot_index']}")
                    if row["mutation_num"] != -1 or row["mutation_score"] != -1:
                        raise ValueError("Unexpected mutation result in an acceptance and coverage observation")
                    replayed.append(
                        {"slot_index": entry["slot_index"], "budget": budget, "condition": condition, **row}
                    )
        finally:
            sys.path.remove(str(workspace))
    return replayed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publisher", type=Path, required=True, help="Checkout of the pinned TestGenEval revision")
    args = parser.parse_args(argv)
    rows = replay(Path(__file__).resolve().parent, args.publisher.resolve(strict=True))
    print(json.dumps({"measured_acceptance_coverage_rows": len(rows), "rows": rows}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
