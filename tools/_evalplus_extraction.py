"""Isolate optional publisher preprocessing from the raw EvalPlus grading path."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from _evalplus_pilot import IMAGE, ROOT, WHEELS, Cohort, problems, read_pin
from _native_benchmark_runtime import ContainerLease, DockerClient, LeaseResources, sha256, stage_inputs, write_json
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

PARSERS = {
    "tree_sitter-0.27.0-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl": "691f917b6e8d4273cfb7756bdf96ced872bca99cfd0b93563c13177effe1ddc6",
    "tree_sitter_python-0.25.0-cp310-abi3-manylinux1_x86_64.manylinux_2_28_x86_64.manylinux_2_5_x86_64.whl": "86f118e5eecad616ecdb81d171a36dde9bef5a0b21ed71ea9c3e390813c3baf5",
}
EXTRACTOR = Path(__file__).with_name("_evalplus_extract_worker.py")
LIMITS = LeaseResources(memory_bytes=512 * 1024**2, tmpfs_bytes=64 * 1024**2, executable_workspace=True)


def extract(
    assets: Path, runtime: Path, output: Path, entries: list[dict[str, str]], *, cohort: Cohort = Cohort.PILOT
) -> list[dict[str, Any]]:
    """Process a bounded batch of task IDs and complete module replies, preserving order."""
    if not isinstance(entries, list) or not 1 <= len(entries) <= 72:
        raise ValueError("Invalid batch size")
    return extract_tasks(assets, runtime, output, entries, problems(assets, cohort=cohort))


def extraction_files(assets: Path, entries: list[dict[str, str]], tasks: dict[str, Any]) -> dict[str, bytes]:
    if not 1 <= len(entries) <= 72:
        raise ValueError("Invalid batch size")
    batch = []
    for row in entries:
        if not isinstance(row, dict) or set(row) != {"task_id", "solution"} or not isinstance(row["solution"], str):
            raise ValueError("Expected a task and one unedited response")
        batch.append((tasks[row["task_id"]]["entry_point"], row["solution"]))
    inputs = json.dumps(batch).encode()
    if len(inputs) > 1024**2:
        raise ValueError("Batch exceeds the extraction budget")
    files = {
        name: read_pin(assets / name, digest)
        for name, digest in (WHEELS | PARSERS).items()
        if name.startswith(("tree_sitter", "evalplus-"))
    }
    files.update({"entries.json": inputs, "extract.py": EXTRACTOR.read_bytes()})
    return files


def extract_tasks(
    assets: Path, runtime: Path, output: Path, entries: list[dict[str, str]], tasks: dict[str, Any]
) -> list[dict[str, Any]]:
    files = extraction_files(assets, entries, tasks)
    output = checked_path(output)
    if output == ROOT / ".venv" or not output.is_relative_to(ROOT / ".venv"):
        raise ValueError("Expected private extraction directory")
    output.mkdir(parents=True)
    client = DockerClient(ROOT, output / "client", runtime)
    if client.reference != IMAGE:
        raise ValueError("Unexpected extraction runtime")
    lease = ContainerLease(
        client,
        output / "lease.json",
        seconds=200,
        resources=LIMITS,
    )
    try:
        identity = lease.create()
        lease.start()
        packet = stage_inputs(lease, output / "packet", files, retain_packet=False)
        raw = client.run(
            "extract",
            [
                "container",
                "exec",
                "--user=65534:65534",
                identity,
                "python",
                "-I",
                "-B",
                "/tmp/benchmark-inputs/extract.py",
            ],
            timeout=120,
        )
    finally:
        lease.close()
    values = strict_json(raw.decode("utf8"))
    if not isinstance(values, list) or not all(isinstance(s, str) for s in values):
        raise ValueError("Invalid publisher extraction output")
    records = []
    for i, (row, text) in enumerate(zip(entries, values, strict=True), 1):
        content = text.encode()
        records.append(
            dict(
                position=i,
                task_id=row["task_id"],
                original_sha256=sha256(row["solution"].encode()),
                solution_sha256=sha256(content),
            )
        )
        (output / f"{i:02d}.py").write_bytes(content)
    write_json(output / "extraction.json", dict(packet_sha256=packet, native_sha256=sha256(raw), records=records))
    return records
