"""One BigCodeBench verdict per isolated container. No model or network clients."""

from __future__ import annotations

import ast
import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from _evalplus_pilot import IMAGE, ROOT
from _muse_pair import encode, pinned, sha256
from _native_benchmark_runtime import ContainerLease, DockerClient, LeaseResources, NativeInputFile, stage_inputs
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

WORKER = Path(__file__).with_name("_bigcodebench_worker.py")
LOCK = ROOT / "benchmarks/agent-effectiveness/development/muse-library-functions/wheels.json"
LOCK_SHA256 = "73c256d79b591e557d724e9c325fd66a4da5cc7d2185c963379d006c859ddcf2"
IMAGE_ID = "sha256:4b74c6e5e78ddbfdaa81ef4dd02520c3c5b727309a2fbe2af73584ab933d0173"
LIMITS = LeaseResources(memory_bytes=3 * 1024**3, tmpfs_bytes=768 * 1024**2, pids_limit=48, executable_workspace=True)


def cases(task: dict[str, Any]) -> int:
    """Count declared test methods without executing any publisher code on the host."""
    suite = ast.parse(task["test"])
    (case,) = (c for c in suite.body if isinstance(c, ast.ClassDef) and c.name == "TestCases")
    names = [s.name for s in case.body if isinstance(s, ast.FunctionDef) and s.name.startswith("test")]
    if not names or len(set(names)) != len(names):
        raise ValueError("Invalid publisher test inventory")
    return len(names)


def validate(task: dict[str, Any], result: dict[str, Any]) -> None:
    issues = result["reported_issues"]
    if (
        set(result) != {"task_id", "status", "declared_tests", "reported_issues"}
        or result["task_id"] != task["task_id"]
        or type(result["declared_tests"]) is not int
        or result["declared_tests"] != cases(task)
        or type(issues) is not int
        or issues < 0
        or result["status"] not in ("pass", "fail", "timeout")
        or result["status"] == "pass"
        and issues
        or result["status"] == "fail"
        and not issues
    ):
        raise ValueError("Inconsistent BigCodeBench verdict")


def stage(lease: ContainerLease, out: Path, files: dict[str, NativeInputFile | bytes]) -> str:
    """Keep the large temporary transfer in the configured scratch area. Retain the acknowledgement."""
    with tempfile.TemporaryDirectory() as temp:
        packet = Path(temp) / "packet"
        try:
            return stage_inputs(lease, packet, files, retain_packet=False, timeout=60)
        finally:
            if packet.exists():
                shutil.copytree(packet, out / "packet")


def grade(assets: Path, runtime: Path, out: Path, task: dict[str, Any], solution: bytes) -> dict[str, Any]:
    """Only the submission, original tests and pinned runtime enter the evaluator."""
    out = checked_path(out)
    if not out.is_relative_to(ROOT / ".venv") or len(solution) > 1024**2:
        raise ValueError("Use a new private directory and a bounded submission")
    solution.decode()
    files: dict[str, NativeInputFile | bytes] = {}
    for name, digest in strict_json(pinned(LOCK, LOCK_SHA256)).items():
        wheel = checked_path(assets / name)
        files[name] = NativeInputFile(wheel, wheel.stat().st_size, digest)
    worker = WORKER.read_bytes()
    files["worker.py"] = worker
    files["test.json"] = encode({k: task[k] for k in ("task_id", "entry_point", "test")})
    files["module.py"] = solution
    out.mkdir(parents=True)
    client = DockerClient(ROOT, out / "client", runtime)
    if client.reference != IMAGE or client.image_id != IMAGE_ID:
        raise ValueError("Unexpected BigCodeBench runtime")
    lease = ContainerLease(client, out / "lease.json", seconds=400, resources=LIMITS)
    try:
        identity = lease.create()
        lease.start()
        packet = stage(lease, out, files)
        raw = client.run(
            "evaluate",
            [
                "container",
                "exec",
                "--user=65534:65534",
                "--env=OPENBLAS_NUM_THREADS=1",
                "--env=OMP_NUM_THREADS=1",
                "--env=HOME=/tmp",
                "--env=MPLBACKEND=Agg",
                identity,
                "python",
                "-I",
                "-B",
                "/tmp/benchmark-inputs/worker.py",
            ],
            timeout=290,
        )
    finally:
        lease.close()
    result = strict_json(raw)
    validate(task, result)
    receipt = dict(
        worker_sha256=sha256(worker),
        packet_sha256=packet,
        native_sha256=sha256(raw),
        solution_sha256=sha256(solution),
        result=result,
    )
    (out / "grade.json").write_bytes(encode(receipt))
    return receipt


def verify_processes(out: Path, identity: str) -> None:
    """Verify ownership and cleanup including the separate transfer client."""
    clients = strict_json((out / "client/processes.json").read_bytes())
    transfer = strict_json((out / "packet/process.json").read_bytes())
    (evaluation,) = (c for c in clients if c["argv"][-1] == "/tmp/benchmark-inputs/worker.py")
    for record in [*clients, transfer]:
        process = record["process"]
        if process["job_active_processes_after_cleanup"] != 0 or process["termination_reason"] is not None:
            raise ValueError("Unclean client shutdown")
    for record in (transfer, evaluation):
        if not identity or identity not in record["argv"] or record["process"]["exit_code"] != 0:
            raise ValueError("Missing or incomplete container execution")


def replay(out: Path, task: dict[str, Any], solution: bytes) -> dict[str, Any]:
    """Reconcile a retained grade with its native stream and closure records."""
    out = checked_path(out)
    record = strict_json((out / "grade.json").read_bytes())
    (stream,) = (out / "client").glob("*-evaluate.stdout.native")
    native = strict_json(pinned(stream, record["native_sha256"]))
    validate(task, native)
    lease = strict_json((out / "lease.json").read_bytes())
    verify_processes(out, lease["container_id"])
    ack = strict_json((out / "packet/stdout.native").read_bytes())
    if (
        lease["stage"] != "closed"
        or lease["image_id"] != IMAGE_ID
        or encode(lease["resources"]) != encode(asdict(LIMITS))
        or ack.get("uid") != 0
        or type(ack.get("bytes")) is not int
        or ack["bytes"] <= 0
        or ack["sha256"] != record["packet_sha256"]
        or record["worker_sha256"] != sha256(WORKER.read_bytes())
        or record["solution_sha256"] != sha256(solution)
        or encode(record["result"]) != encode(native)
    ):
        raise ValueError("Unbound or unfinished BigCodeBench grade")
    return record
