"""Replay a retained Cosmic Ray 8.3.15 publisher mutation session without running tests."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import tempfile
import zipfile
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _trial_transcript import strict_json

_MIB = 1024**2
_INPUTS = {
    "task-instance.json",
    "launch.py",
    "mutation-worker.py",
    "evaluator-assets.json",
    "working-source.json",
    "publisher-sources.json",
}
_CORE = {"filtered-test.py.txt", "mutation.sqlite", "mutation.toml"}
_TERMINAL = {"cr-rate.stdout.native", "cr-report.stdout.native"}
_METHOD = {
    "checkpoint.json",
    "cleanup.json",
    "controller-proof.json",
    "native.stderr",
    "native.stdout",
    "stage-plan.json",
}


@dataclass(frozen=True)
class Snapshot:
    specs: dict[str, tuple[Any, ...]]
    results: dict[str, tuple[Any, ...]]

    @classmethod
    def from_file(cls, path: Path) -> Snapshot:
        with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("Mutation database integrity check failed")
            items = db.execute("SELECT job_id FROM work_items").fetchall()
            specs = db.execute(
                "SELECT job_id, module_path, operator_name, operator_args, occurrence, start_pos_row, start_pos_col,"
                " end_pos_row, end_pos_col FROM mutation_specs"
            ).fetchall()
            results = db.execute(
                "SELECT job_id, worker_outcome, test_outcome, diff, output FROM work_results"
            ).fetchall()
        roster = {row[0] for row in items}
        snapshot = cls({row[0]: row[1:] for row in specs}, {row[0]: row[1:] for row in results})
        if (
            not roster
            or len(roster) != len(items)
            or len(snapshot.specs) != len(specs)
            or len(snapshot.results) != len(results)
            or roster != snapshot.specs.keys()
            or not snapshot.results.keys() <= roster
        ):
            raise ValueError("Mutation database contains an inconsistent roster")
        return snapshot

    def preserves(self, previous: Snapshot) -> bool:
        return self.specs == previous.specs and all(
            self.results.get(job) == result for job, result in previous.results.items()
        )


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _rows_digest(rows: dict[str, tuple[Any, ...]]) -> str:
    return _digest(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def replay_terminal(snapshot: Snapshot, rate: bytes, report: bytes) -> tuple[dict[str, Any], dict[str, int]]:
    """Check the complete native job report and independently derive the publisher score."""
    total = len(snapshot.specs)
    if not total or snapshot.results.keys() != snapshot.specs.keys():
        raise ValueError("A partial session cannot carry a full mutation score")
    outcomes = Counter((row[0], row[1]) for row in snapshot.results.values())
    workers = {"NORMAL", "EXCEPTION", "ABNORMAL", "NO_TEST", "SKIPPED"}
    tests = {"KILLED", "SURVIVED", "INCOMPETENT", None}
    if any(worker not in workers or test not in tests for worker, test in outcomes):
        raise ValueError("Mutation database contains an unknown outcome")
    survivors = sum(count for (_, test), count in outcomes.items() if test == "SURVIVED")
    native_rate = f"{(1 - (total - survivors) / total) * 100:.2f}"
    if rate.decode("ascii").split() != [native_rate] * 3:
        raise ValueError("Native survival rate disagrees with the completed outcome rows")
    lines = report.decode("utf-8").rstrip("\r\n").splitlines()
    if lines[-3:] != [
        f"total jobs: {total}",
        f"complete: {total} (100.00%)",
        f"surviving mutants: {survivors} ({native_rate}%)",
    ]:
        raise ValueError("Native report summary disagrees with the database")
    reports = lines[:-3]
    if len(reports) != 3 * total:
        raise ValueError("Native report does not enumerate every completed job exactly once")
    seen = set()
    for header, mutation, outcome in zip(reports[::3], reports[1::3], reports[2::3], strict=True):
        job = header.removeprefix("[job-id] ")
        if header == job or job in seen or job not in snapshot.results:
            raise ValueError("Native report contains an unexpected or repeated job ID")
        module, operator, _, occurrence, *_ = snapshot.specs[job]
        worker, test, *_ = snapshot.results[job]
        test_label = "None" if test is None else f"TestOutcome.{test}"
        test_value = "None" if test is None else test.lower()
        # Cosmic Ray formats its string enums by value on Python 3.8 and by name on newer Python.
        old_format = f"worker outcome: {worker.lower().replace('_', '-')}, test outcome: {test_value}"
        new_format = f"worker outcome: WorkerOutcome.{worker}, test outcome: {test_label}"
        if mutation != f"{module} {operator} {occurrence}" or outcome not in {old_format, new_format}:
            raise ValueError(f"Native report disagrees with the recorded job {job}")
        seen.add(job)
    numeric_rate = float(native_rate)
    return {
        "publisher_mutation_score": 100 - numeric_rate,
        "publisher_mutation_uncertainty": 0.0,
        "native_rate": numeric_rate,
        "native_bounds": [numeric_rate, numeric_rate],
        "native_complete_jobs": total,
    }, {f"{worker}/{test}": count for (worker, test), count in sorted(outcomes.items(), key=lambda item: str(item[0]))}


def _event(stream: bytes, prefix: bytes) -> Any:
    events = [line[len(prefix) :] for line in stream.splitlines() if line.startswith(prefix)]
    if len(events) != 1:
        raise ValueError(f"Expected exactly one native event {prefix.decode().strip()}")
    return strict_json(events[0])


def _check_archive(archive: zipfile.ZipFile) -> tuple[set[str], list[str]]:
    members = archive.infolist()
    names = {member.filename for member in members}
    if (
        len(names) != len(members)
        or len(names) > 200
        or any(member.file_size > 32 * _MIB or member.is_dir() for member in members)
        or sum(member.file_size for member in members) > 256 * _MIB
    ):
        raise ValueError("Archive exceeds the replay bounds or contains duplicate members")
    stages = sorted({name.split("/")[0] for name in names if "/" in name})
    if not stages or len(stages) > 16 or stages != [f"stage-{number:02d}" for number in range(len(stages))]:
        raise ValueError("Mutation stages must form one consecutive sequence starting at stage 00")
    return names, stages


def _stage(
    archive: zipfile.ZipFile,
    names: set[str],
    prefix: str,
    database: Path,
    input_digests: dict[str, str],
) -> tuple[dict[str, Any], Snapshot]:
    def read(name: str) -> bytes:
        return archive.read(f"{prefix}/{name}")

    checkpoint_bytes = read("checkpoint.json")
    checkpoint = strict_json(checkpoint_bytes)
    binding = checkpoint["binding"]
    plan_raw = read("stage-plan.json")
    plan = strict_json(plan_raw)
    proof = strict_json(read("controller-proof.json"))
    cleanup = strict_json(read("cleanup.json"))
    stdout = read("native.stdout")
    if (
        binding["task_input_sha256"] != input_digests["task-instance.json"]
        or binding["asset_manifest_sha256"] != input_digests["evaluator-assets.json"]
        or proof["launch_sha256"] != input_digests["launch.py"]
        or proof["worker_sha256"] != input_digests["mutation-worker.py"]
        or plan["binding"] != binding
        or plan["mode"] != checkpoint["stage"]
        or proof["stage_plan_sha256"] != _digest(plan_raw)
        or proof["checkpoint_sha256"] != _digest(checkpoint_bytes)
        or proof["testbed_image_id"] != binding["testbed_image_id"]
        or proof["publisher_revision"] != binding["publisher_revision"]
        or proof["stdout_sha256"] != _digest(stdout)
        or proof["stderr_sha256"] != _digest(read("native.stderr"))
        or _event(stdout, b"PUBLISHER_MUTATION ") != checkpoint
        or _event(stdout, b"TESTBED_VERSIONS ")["cosmic-ray"] != "8.3.15"
        or proof["process"]["exit_code"] != 0
        or proof["process"]["job_active_processes_after_cleanup"] != 0
        or proof["process"]["termination_reason"] is not None
        or cleanup["lease_stage"] != "closed"
        or cleanup["owned_containers_after_cleanup"] != 0
        or cleanup["owned_client_processes_after_cleanup"] != 0
    ):
        raise ValueError(f"Native execution evidence differs at {prefix}")
    outputs = _CORE.copy()
    if checkpoint["stage"] == "capture":
        outputs.add("publisher-capture.eval.log")
    if checkpoint["terminal_score"] is not None:
        outputs.update(_TERMINAL)
    if set(checkpoint["outputs"]) != outputs or names != {f"{prefix}/{name}" for name in _METHOD | outputs}:
        raise ValueError(f"Mutation output inventory differs at {prefix}")
    for name in sorted(outputs):
        raw = read(name)
        if checkpoint["outputs"][name] != {"sha256": _digest(raw), "bytes": len(raw)}:
            raise ValueError(f"Mutation output differs at {prefix}/{name}")
        if name == "mutation.sqlite":
            database.write_bytes(raw)
    snapshot = Snapshot.from_file(database)
    if (
        len(snapshot.specs) != checkpoint["total_jobs"]
        or len(snapshot.results) != checkpoint["completed_jobs"]
        or _rows_digest(snapshot.specs) != checkpoint["roster_sha256"]
        or _rows_digest(snapshot.results) != checkpoint["result_rows_sha256"]
    ):
        raise ValueError(f"Mutation database does not match the recorded checkpoint at {prefix}")
    if checkpoint["stage"] == "capture":
        coverage = re.findall(rb"CoverageLOG:\s*([0-9.]+)%", read("publisher-capture.eval.log"))
        if not coverage or float(coverage[-1]) != plan["previous_filtered_coverage"]:
            raise ValueError("Initial filtered coverage does not match the admitted observation")
    return checkpoint, snapshot


def replay(archive_path: Path) -> dict[str, Any]:
    """Validate a source-bound checkpoint chain and replay the terminal score if available."""
    with zipfile.ZipFile(archive_path) as archive, tempfile.TemporaryDirectory(prefix="skill-mutation-") as scratch:
        names, stages = _check_archive(archive)
        if {name for name in names if "/" not in name} != _INPUTS:
            raise ValueError("Archive must contain the admitted publisher inputs and launcher sources")
        inputs = {name: archive.read(name) for name in sorted(_INPUTS)}
        input_digests = {name: _digest(data) for name, data in inputs.items()}
        task = strict_json(inputs["task-instance.json"])
        source = strict_json(inputs["working-source.json"])
        publisher = strict_json(inputs["publisher-sources.json"])
        counts = []
        previous: Snapshot | None = None
        prior_checkpoint: dict[str, Any] | None = None
        score = None
        outcomes = None
        for index, prefix in enumerate(stages):
            checkpoint, snapshot = _stage(
                archive,
                {name for name in names if name.startswith(prefix + "/")},
                prefix,
                Path(scratch) / "mutation.sqlite",
                input_digests,
            )
            binding = checkpoint["binding"]
            score = checkpoint["terminal_score"]
            if previous is None:
                if (
                    checkpoint["stage"] != "capture"
                    or checkpoint["prior_completed_jobs"] != 0
                    or not 0 < len(snapshot.results) < len(snapshot.specs)
                    or score is not None
                    or binding["task"] != task["id"]
                    or binding["publisher_revision"] != publisher["revision"]
                    or binding["frame_sha256"] != source["frame_sha256"]
                    or binding["production_blob"] != source["expected_after_publisher_apply"][task["code_file"]]
                    or binding["prediction_sha256"] != _digest(task["preds"]["full"][0].encode("utf-8"))
                    or binding["publisher_project_patch_sha256"] != _digest(task["patch"].encode("utf-8"))
                ):
                    raise ValueError("Initial checkpoint does not match the admitted publisher task")
            else:
                assert prior_checkpoint is not None
                if (
                    checkpoint["stage"] != "resume"
                    or checkpoint["prior_completed_jobs"] != len(previous.results)
                    or binding != prior_checkpoint["binding"]
                    or not snapshot.preserves(previous)
                    or (score is None and len(snapshot.results) <= len(previous.results))
                    or any(
                        checkpoint["outputs"][name] != prior_checkpoint["outputs"][name]
                        for name in ("filtered-test.py.txt", "mutation.toml")
                    )
                ):
                    raise ValueError(f"Resume does not preserve the tests, specifications, or prior rows at {prefix}")
            if score is not None:
                if (
                    index + 1 != len(stages)
                    or checkpoint["reached_slice_deadline"]
                    or checkpoint["resume_process_exit_code"] != 0
                ):
                    raise ValueError("Mutation score was reported before a successful terminal stage")
                replayed, outcomes = replay_terminal(
                    snapshot,
                    archive.read(f"{prefix}/cr-rate.stdout.native"),
                    archive.read(f"{prefix}/cr-report.stdout.native"),
                )
                if score != replayed:
                    raise ValueError("Recorded mutation score differs from the native outcomes")
            counts.append(len(snapshot.results))
            previous, prior_checkpoint = snapshot, checkpoint
    if previous is None or prior_checkpoint is None:
        raise ValueError("No mutation checkpoint was retained")
    binding = prior_checkpoint["binding"]
    return {
        "task": binding["task"],
        "slot": binding["slot"],
        "frame_sha256": binding["frame_sha256"],
        "checkpoint_completed_jobs": counts,
        "total_jobs": prior_checkpoint["total_jobs"],
        "terminal_score": score,
        "outcomes": outcomes,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Admitted native mutation evidence ZIP")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = replay(args.archive)
    except (OSError, ValueError, TypeError, KeyError, IndexError, sqlite3.Error, zipfile.BadZipFile) as error:
        print(json.dumps({"ok": False, "errors": [str(error)]}))
        return 1
    print(json.dumps({"ok": True, **result}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
