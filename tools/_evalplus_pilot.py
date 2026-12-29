"""Frozen public Python sequence tasks from EvalPlus 0.3.1."""

from __future__ import annotations

import gzip
import json
import re
from enum import Enum
from itertools import permutations
from pathlib import Path
from typing import Any

from _native_benchmark_runtime import ContainerLease, DockerClient, LeaseResources, sha256, stage_inputs, write_json
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "docker.io/library/python@sha256:080b4f1282edb604b21e61dfca35d1d215ed6cd1c17de27ccfc34e6fadc4ee49"
IMAGE_ID = "sha256:4b74c6e5e78ddbfdaa81ef4dd02520c3c5b727309a2fbe2af73584ab933d0173"
WORKER = Path(__file__).with_name("_evalplus_worker.py")
WHEELS = {
    "evalplus-0.3.1-py3-none-any.whl": "cd601debb67419113d10ac5c3317689d847f27de5d8cf3837975f3cab571b75d",
    "numpy-2.5.5-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl": "c48960d420e90cf305cb1fde0d4e6082cc90512cda87a9acf0b6e04e91cf4abe",
    "psutil-7.2.2-cp36-abi3-manylinux2010_x86_64.manylinux_2_12_x86_64.manylinux_2_28_x86_64.whl": "076a2d2f923fd4821644f5ba89f059523da90dc9014e85f8e45a5774ca5bc6f9",
}
DATASETS = {
    "HumanEvalPlus.jsonl.gz": "272720b90ac375502c8ed23cd791c2a93dfb22a911641a494da74a426c09f101",
    "MbppPlus.jsonl.gz": "af43697e8791c4c149bdfd6b489d8b5412507551ac20e28a439f650b8225db63",
}
ARMS = ("default", "karpathy", "collection")
ORDERS = tuple(permutations(ARMS))
SEQUENCES = re.compile(r"\b(?:lists?|tuples?|sequences?|arrays?|iterables?)\b", re.IGNORECASE)
STATUSES = ("pass", "fail", "timeout")
COHORT_SIZE = 12
# The publisher caps the solution process at 4 GiB. The controller and reference data share the container.
TRANSFER_MEMORY_BYTES = 6 * 1024**3


PILOT_LIMITS = LeaseResources(memory_bytes=2 * 1024**3, tmpfs_bytes=384 * 1024**2, executable_workspace=True)
TRANSFER_LIMITS = LeaseResources(
    memory_bytes=TRANSFER_MEMORY_BYTES, tmpfs_bytes=384 * 1024**2, executable_workspace=True
)


def read_pin(path: Path, expected: str) -> bytes:
    """Check exact input bytes before decoding, decompressing or transferring them."""
    with path.open("rb") as stream:
        raw = stream.read(16 * 1024**2 + 1)
    if len(raw) > 16 * 1024**2 or sha256(raw) != expected:
        raise ValueError("Unexpected EvalPlus input")
    return raw


class Cohort(Enum):
    """Fixed development windows. The rank key never includes study outcomes."""

    PILOT = 0
    TRANSFER = 1
    REVISED = 2

    @property
    def window(self) -> slice:
        start = COHORT_SIZE * self.value
        return slice(start, start + COHORT_SIZE)


def select(rows: list[dict[str, Any]], *, cohort: Cohort = Cohort.PILOT) -> list[dict[str, Any]]:
    """Rank by ID alone after filtering the prompt, independently of any solution or outcome."""
    eligible = [row for row in rows if SEQUENCES.search(row["prompt"])]
    if len(eligible) < cohort.window.stop or len({row["task_id"] for row in rows}) != len(rows):
        raise ValueError("Incomplete or ambiguous task frame")
    return sorted(eligible, key=lambda row: sha256(("python-sequences-v1/" + row["task_id"]).encode()))[cohort.window]


def publisher_rows(assets: Path, name: str) -> list[dict[str, Any]]:
    """Read the pinned publisher archive. Some numeric test inputs overflow binary64."""
    raw = gzip.decompress(read_pin(assets / name, DATASETS[name]))
    return [json.loads(line) for line in raw.splitlines()]


def problems(assets: Path, *, cohort: Cohort = Cohort.PILOT) -> dict[str, dict[str, Any]]:
    """Keep benchmark data private to the controller. Alternate the two datasets."""
    groups = []
    for name in DATASETS:
        groups.append(select(publisher_rows(assets, name), cohort=cohort))
    return {row["task_id"]: row for pair in zip(*groups, strict=True) for row in pair}


def schedule(tasks: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """The public schedule contains no answers, test inputs or hidden metadata."""
    return [
        {"task_id": key, "prompt_sha256": sha256(row["prompt"].encode()), "condition": condition}
        for index, (key, row) in enumerate(tasks.items())
        for condition in ORDERS[(index // 2 + index % 2) % len(ORDERS)]
    ]


def check_grade(result: Any, problem: dict[str, Any]) -> None:
    """Require the published counts. A task may have no additional cases, but must have base cases."""
    if (
        not isinstance(result, dict)
        or set(result) != {"task_id", "cases", "base", "plus"}
        or result["task_id"] != problem["task_id"]
        or not isinstance(result["cases"], dict)
        or set(result["cases"]) != {"base", "plus"}
    ):
        raise ValueError("Unexpected evaluator result")
    for split in ("base", "plus"):
        count = result["cases"][split]
        if (
            type(count) is not int
            or (split == "base" and count <= 0)
            or count != len(problem[split + "_input"])
            or result[split] not in STATUSES
        ):
            raise ValueError("Incomplete evaluator result")


def run_worker(runtime: Path, output: Path, files: dict[str, bytes], *, cohort: Cohort) -> tuple[str, bytes]:
    """Stage an EvalPlus run and close the lease before returning the packet identity and native stream."""
    output = checked_path(output)
    if output == ROOT / ".venv" or not output.is_relative_to(ROOT / ".venv"):
        raise ValueError("Use a new private capture directory under .venv")
    output.mkdir(parents=True)
    client = DockerClient(ROOT, output / "client", runtime)
    if client.reference != IMAGE:
        raise ValueError("Unexpected Python runtime")
    lease = ContainerLease(
        client,
        output / "lease.json",
        seconds=245,
        resources=PILOT_LIMITS if cohort is Cohort.PILOT else TRANSFER_LIMITS,
    )
    try:
        identity = lease.create()
        lease.start()
        packet = stage_inputs(lease, output / "packet", files, retain_packet=False)
        raw = client.run(
            "evaluate",
            [
                "container",
                "exec",
                "--user=65534:65534",
                "--env=OPENBLAS_NUM_THREADS=1",
                identity,
                "python",
                "-I",
                "-B",
                "/tmp/benchmark-inputs/worker.py",
            ],
            timeout=160,
        )
    finally:
        lease.close()
    return packet, raw


def grade(
    assets: Path, runtime: Path, output: Path, task_id: str, solution: bytes | None, *, cohort: Cohort = Cohort.PILOT
) -> dict[str, Any]:
    """Run a single unedited module. None requests a publisher reference control only."""
    task = problems(assets, cohort=cohort)[task_id]
    return grade_task(
        runtime,
        output,
        task,
        solution,
        {name: read_pin(assets / name, digest) for name, digest in WHEELS.items()},
        cohort=cohort,
    )


def grading_files(task: dict[str, Any], solution: bytes | None, wheels: dict[str, bytes]) -> dict[str, bytes]:
    """Build the same native packet for execution and independent offline replay."""
    files = dict(wheels)
    files["worker.py"] = WORKER.read_bytes()
    files["problem.json"] = json.dumps(task).encode()
    if solution is not None:
        solution.decode("utf-8")
        if len(solution) > 1024**2:
            raise ValueError("Solution exceeds the pilot reply budget")
        files["solution.py"] = solution
    return files


def grade_task(
    runtime: Path,
    output: Path,
    task: dict[str, Any],
    solution: bytes | None,
    wheels: dict[str, bytes],
    *,
    cohort: Cohort,
) -> dict[str, Any]:
    files = grading_files(task, solution, wheels)
    packet, raw = run_worker(runtime, output, files, cohort=cohort)
    result = strict_json(raw.decode("utf-8"))
    check_grade(result, task)
    receipt = {
        "packet_sha256": packet,
        "worker_sha256": sha256(files["worker.py"]),
        "solution_sha256": None if solution is None else sha256(solution),
        "native_sha256": sha256(raw),
        "result": result,
    }
    write_json(output / "grade.json", receipt)
    return receipt
