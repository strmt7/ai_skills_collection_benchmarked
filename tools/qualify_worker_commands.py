"""Check direct and tool-mediated commands in a disposable, offline Linux worker."""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import re
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import qualify_worker_discovery as worker
from _command_evidence import WARNING, verify
from _native_benchmark_runtime import DockerClient, NativeInputFile, write_json
from _trial_transcript import strict_json
from _worker_request_check import SOURCES as PROBE_SOURCES
from qualify_trial_context import same_json

SOURCES = ("_discovery_worker.py", *PROBE_SOURCES)


def scripts() -> dict[str, bytes]:
    return {
        "worker.py": Path(__file__).with_name("_command_worker.py").read_bytes(),
        **{name: Path(__file__).with_name(name).read_bytes() for name in SOURCES},
    }


def measure(
    output: Path, runtime: Path, archive: Path | None, *, submission: tuple[bytes, bytes] | None = None
) -> None:
    output = output.resolve()
    if not output.is_relative_to(worker.ROOT / ".venv") or output.exists():
        raise ValueError("Use a new command directory under .venv")
    declaration = runtime.read_bytes()
    spec = strict_json(declaration)
    if not isinstance(spec, dict) or spec.get("image_reference") != worker.IMAGE or spec.get("schema_version") != 1:
        raise ValueError("Use the pinned Linux worker manifest")
    output.mkdir(parents=True)
    (output / "runtime.json").write_bytes(declaration)
    with TemporaryDirectory(dir=output) as temp:
        scratch = Path(temp)
        inputs: dict[str, bytes | NativeInputFile] = {**scripts()}
        if submission is not None:
            inputs["task.txt"], inputs["reply.json"] = submission
        inputs["codex"] = worker.prepare_client(scratch, archive, with_helper=True, with_bwrap=True)
        for name, pin in ((worker.HELPER, worker.HELPER_PIN), ("bwrap", worker.BWRAP)):
            inputs[name] = NativeInputFile(scratch / name, pin["bytes"], pin["sha256"])
        client = DockerClient(worker.ROOT, output / "client", output / "runtime.json")
        with worker.worker_command(client, output, inputs) as command:
            client.run("commands", command, timeout=100)


def namespace_warnings(stderr: bytes) -> int:
    """Recognize the pinned client diagnostic, preserving the original colored bytes."""
    lines = re.sub(r"\x1b\[[0-9;]*m", "", stderr.decode()).splitlines()
    pattern = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z ERROR codex_app_server: " + re.escape(WARNING)
    if any(re.fullmatch(pattern, line) is None for line in lines):
        raise ValueError("Unexpected app-server diagnostics")
    return len(lines)


def verify_processes(capture: Path, stage: dict[str, Any], output_size: int) -> str:
    """Bind the unprivileged worker and final owner query to their native process receipts."""
    client = capture.parent
    journal = client / "processes.json"
    if journal.stat().st_size > worker.MIB:
        raise ValueError("Oversized process journal")
    raw = journal.read_bytes()
    records = strict_json(raw)
    try:
        index = int(capture.name.split("-")[0])
        token, identity = stage["token"], stage["container_id"]
        if not re.fullmatch("[0-9a-f]{32}", token) or not re.fullmatch("[0-9a-f]{64}", identity):
            raise ValueError("Invalid worker identity")
        if not isinstance(records, list) or not 1 <= index < len(records):
            raise ValueError("Missing worker or cleanup process")
        for record in records:
            job = record["process"]
            if (
                job["assigned_before_resume"] is not True
                or job["kill_on_close"] is not True
                or job["windows_job"] is not True
                or job["termination_reason"] is not None
                or not same_json(job["job_active_processes_after_cleanup"], 0)
            ):
                raise ValueError("Incomplete process cleanup")
        final = records[-1]
        run = [
            "container",
            "exec",
            "--user=65534:65534",
            identity,
            "python",
            "-I",
            "-B",
            "/tmp/benchmark-inputs/worker.py",
        ]
        query = [
            "container",
            "ls",
            "--all",
            "--no-trunc",
            "--filter",
            f"label={DockerClient.owner_label}={token}",
            "--format",
            "{{.ID}}",
        ]
        # Filenames follow launch order. The journal follows completion order,
        # so a lease renewal can finish ahead of an earlier worker invocation.
        matches = [record for record in records[:-1] if record["argv"][5:] == run]
        if len(matches) != 1:
            raise ValueError("Missing or repeated worker invocation")
        command = matches[0]
        prefix = command["argv"][:5]
        if len(prefix) != 5 or prefix[1::2] != ["--host", "--config"] or final["argv"] != prefix + query:
            raise ValueError("Wrong worker or cleanup target")
        for record, size in ((command, output_size), (final, 0)):
            if not same_json(record["process"]["exit_code"], 0) or not same_json(
                record["process"]["output_bytes"], size
            ):
                raise ValueError("Worker exit or output size mismatch")
        if any(
            (client / f"{len(records):03d}-owned-identities.{stream}.native").stat().st_size
            for stream in ("stdout", "stderr")
        ):
            raise ValueError("Nonempty final owner query")
    except (IndexError, KeyError, TypeError) as error:
        raise ValueError("Malformed worker process receipts") from error
    return hashlib.sha256(raw).hexdigest()


def read_capture(directory: Path) -> tuple[bytes, dict[str, Any]]:
    stage_bytes = (directory / "stage.json").read_bytes()
    stage = strict_json(stage_bytes)
    if not isinstance(stage, dict) or stage.get("stage") != "closed":
        raise ValueError("Command worker did not close")
    captures = list((directory / "client").glob("*-commands.stdout.native"))
    if len(captures) != 1 or captures[0].stat().st_size > 2 * worker.MIB:
        raise ValueError("Expected one bounded command capture")
    raw = captures[0].read_bytes()
    diagnostics = captures[0].with_name(captures[0].name.replace(".stdout.", ".stderr."))
    if diagnostics.stat().st_size > 65536:
        raise ValueError("Oversized worker diagnostics")
    stderr = diagnostics.read_bytes()
    inventory = {name: hashlib.sha256(data).hexdigest() for name, data in scripts().items()}
    inventory.update(
        {"codex": worker.BINARY["sha256"], worker.HELPER: worker.HELPER_PIN["sha256"], "bwrap": worker.BWRAP["sha256"]}
    )
    return raw, {
        "client_version": worker.VERSION,
        "image_reference": worker.IMAGE,
        "model_inferences": 0,
        "complete_trial_boundary_qualified": False,
        "processes_sha256": verify_processes(captures[0], stage, len(raw) + len(stderr)),
        "stage_sha256": hashlib.sha256(stage_bytes).hexdigest(),
        "capture_sha256": hashlib.sha256(raw).hexdigest(),
        "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
        "namespace_warnings": namespace_warnings(stderr),
        "inputs": inventory,
        "source_sha256": {
            name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in (
                Path(__file__).name,
                "_command_evidence.py",
                "qualify_worker_discovery.py",
                "_native_benchmark_runtime.py",
                "_worker_request_check.py",
                "qualify_trial_context.py",
            )
        },
    }


def reconcile(directory: Path) -> dict[str, Any]:
    raw, receipt = read_capture(directory)
    return {
        "ok": True,
        "scope": "offline_scripted_worker_commands",
        **receipt,
        "observations": verify(raw, receipt["inputs"]),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="Fresh worker evidence directory under .venv")
    mode.add_argument("--check", type=Path, help="Replay a local worker capture offline")
    parser.add_argument("--runtime", type=Path, help="Pinned offline runtime declaration")
    parser.add_argument("--client-archive", type=Path, help="Verified Linux x64 client tarball")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.check and (args.runtime or args.client_archive):
        parser.error("--check uses only the captured files")
    if args.output and not args.runtime:
        parser.error("--output requires --runtime")
    try:
        if args.output:
            measure(args.output, args.runtime, args.client_archive)
        result = reconcile(args.output or args.check)
        if args.output:
            write_json(args.output / "result.json", result)
        elif not same_json(result, strict_json((args.check / "result.json").read_bytes())):
            raise ValueError("Command evidence no longer matches the saved report")
    except (OSError, RuntimeError, ValueError, tarfile.TarError, http.client.HTTPException) as error:
        print(json.dumps({"ok": False, "error": str(error)}) if args.json else str(error))
        return 1
    print(json.dumps(result, indent=2) if args.json else "Verified command results, timeout and interruption cleanup")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
