"""Check controller loss during an active command in two isolated worker leases."""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import sys
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import qualify_worker_commands as commands
import qualify_worker_discovery as worker
from _command_evidence import require
from _native_benchmark_runtime import (
    HEARTBEAT_GRACE_SECONDS,
    ContainerLease,
    DockerClient,
    NativeInputFile,
    sha256,
    write_json,
)
from _trial_transcript import strict_json
from _windows_trial_process import run_owned
from qualify_trial_context import same_json

COMMAND = "sleep 60 & echo $$ $! > active.pid; wait"
PROBE = f"""
import os,sys
from contextlib import redirect_stdout
sys.path.insert(0,"/tmp/benchmark-inputs")
from _command_worker import HOME,INPUT,PROFILE,PROJECT,admit_clean_inputs,environment,capture
if os.getuid()!=65534 or str(INPUT / "worker.py")!=__file__:
    raise RuntimeError("Need isolated worker")
with (INPUT.parent/"inventory.json").open("x") as stream, redirect_stdout(stream):
    admit_clean_inputs()
for path in HOME,PROFILE,PROJECT:
    path.mkdir()
(PROJECT/".git").mkdir()
env=environment()
env["PATH"]=str(INPUT)+os.pathsep+env["PATH"]
capture({COMMAND!r},env,preflight="pwd")
"""
OBSERVE = """
from pathlib import Path
import time,json
marker=Path("/workspace/project/active.pid")
deadline=time.monotonic()+8
while not marker.is_file() or not marker.read_bytes().endswith(b'\\n'):
    if time.monotonic()>=deadline:
        raise RuntimeError("Missing live command")
    time.sleep(.02)
shell,child=map(int,marker.read_text().split())
def observe(pid):
    path=Path(f'/proc/{pid}')
    state=(path/'stat').read_text().rsplit(') ',1)[1].split()
    return dict(pid=pid,parent=int(state[1]),start_ticks=int(state[19]),state=state[0],args=(path/'cmdline').read_bytes().decode().split('\\0')[:-1])
while True:
    rows=[observe(shell),observe(child)]
    if rows[1]['args']==['sleep','60'] or time.monotonic()>=deadline:break
    time.sleep(.01)
parent=observe(rows[0]["parent"])
inputs=json.loads(Path("/tmp/inventory.json").read_bytes())
print(json.dumps(dict(processes=rows, executable=parent["args"][0],inputs=inputs)),flush=True)
"""
LIMIT = 4096

MODES = ("exit", "output_limit")
BOOTSTRAP = "import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from qualify_worker_shutdown import _child;_child(Path.cwd(),Path(sys.argv[2]),sys.argv[3])"


def snapshot(client: DockerClient, identity: str) -> bytes:
    return client.run(
        "observe",
        ["container", "exec", "--user=65534:65534", identity, "python", "-I", "-B", "-c", OBSERVE],
        timeout=12,
    )


def probe_scripts() -> dict[str, bytes]:
    scripts = commands.scripts()
    scripts["_command_worker.py"] = scripts["worker.py"]
    scripts["worker.py"] = PROBE.encode()
    return scripts


def _child(path: Path, bin_dir: Path, mode: str) -> None:
    # Only the disposable interpreter launched inside the outer job may exit abruptly.
    if (
        mode not in MODES
        or path != Path.cwd()
        or not path.is_relative_to(worker.ROOT / ".venv")
        or not sys.flags.isolated
    ):
        raise ValueError("Run through the qualification controller")
    client = DockerClient(worker.ROOT, path / "client", path / "runtime.json")
    inputs: dict[str, bytes | NativeInputFile] = {**probe_scripts()}
    for name, pin in (("codex", worker.BINARY), (worker.HELPER, worker.HELPER_PIN), ("bwrap", worker.BWRAP)):
        inputs[name] = NativeInputFile(bin_dir / name, pin["bytes"], pin["sha256"])
    with worker.worker_command(client, path, inputs) as args, ThreadPoolExecutor(max_workers=1) as pool:
        running = pool.submit(client.run, "commands", args, timeout=40)
        rows = strict_json(snapshot(client, args[3]))
        if running.done():
            running.result()
            raise ValueError("Command already finished")
        check_active(rows)
        write_json(path / "ready.json", rows)
        if mode == "exit":
            os._exit(73)
        sys.stdout.buffer.write(b"!" * (LIMIT + 1))
        sys.stdout.buffer.flush()
        running.result()
        raise ValueError("Controller survived the output limit")


def run_controller(path: Path, bin_dir: Path, mode: str) -> dict[str, Any]:
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP") if k in os.environ}
    env["PATH"] = str(Path(os.environ["SYSTEMROOT"]) / "System32")
    cmd = [sys.executable, "-I", "-B", "-c", BOOTSTRAP, str(Path(__file__).parent), str(bin_dir), mode]
    with open(os.devnull, "rb") as stdin, (path / "stdout").open("xb") as out, (path / "stderr").open("xb") as err:
        return run_owned(
            cmd, cwd=path, stdin=stdin, stdout=out, stderr=err, timeout=100, output_limit=LIMIT, environment=env
        )


def measure(path: Path, bin_dir: Path, mode: str, runtime: bytes) -> None:
    path.mkdir()
    write_path = path / "runtime.json"
    write_path.write_bytes(runtime)
    client = DockerClient(worker.ROOT, path / "monitor", write_path)
    stage = path / "stage.json"
    journal = path / "recovery.json"
    lease = None
    try:
        job = run_controller(path, bin_dir, mode)
        write_json(path / "job.json", job)
        journal.write_bytes(stage.read_bytes())
        lease = ContainerLease.recover(client, journal)
        identity = lease.identity
        if not identity or not lease.owned(identity):
            raise ValueError("No matching live lease after controller loss")
        snapshot(client, identity)
        client.run("watchdog", ["container", "logs", "--follow", identity], timeout=HEARTBEAT_GRACE_SECONDS + 10)
        deadline = time.monotonic() + 5
        while client.ids(lease.token):
            if time.monotonic() >= deadline:
                raise RuntimeError("Worker survived expiry")
            time.sleep(0.2)
        require(lease.owned(identity) is None, "Worker still present after expiry")
    finally:
        if lease is None and stage.is_file():
            if not journal.exists():
                journal.write_bytes(stage.read_bytes())
            lease = ContainerLease.recover(client, journal)
        if lease is not None:
            lease.close()


def check_active(observation: dict[str, Any]) -> None:
    """Check that the pinned client has started the intended shell and its real child."""
    pins = {"codex": worker.BINARY, worker.HELPER: worker.HELPER_PIN, "bwrap": worker.BWRAP}
    expected = {name: sha256(data) for name, data in probe_scripts().items()}
    expected.update({name: pin["sha256"] for name, pin in pins.items()})
    require(observation["inputs"] == expected, "Unexpected worker inputs")
    shell, child = observation["processes"]
    require(
        observation["executable"] == "/tmp/benchmark-inputs/codex"
        and shell["args"] == ["/bin/bash", "-c", COMMAND]
        and child["args"] == ["sleep", "60"]
        and all(row["state"] in ("R", "S") for row in (shell, child))
        and all(type(pid) is int and pid > 1 for pid in (shell["parent"], shell["pid"], child["parent"], child["pid"]))
        and len({shell["parent"], shell["pid"], child["pid"]}) == 3
        and child["parent"] == shell["pid"]
        and all(type(row["start_ticks"]) is int for row in (shell, child))
        and 0 < shell["start_ticks"] <= child["start_ticks"],
        "Expected a live client, shell and sleeping child",
    )


def check_job(job: dict[str, Any], mode: str, stdout: bytes, stderr: bytes) -> None:
    expected = b"!" * (LIMIT + 1) if mode == "output_limit" else b""
    require(
        mode in MODES
        and stdout == expected
        and not stderr
        and job["windows_job"] is True
        and job["assigned_before_resume"] is True
        and job["kill_on_close"] is True
        and same_json(job["job_active_processes_after_cleanup"], 0)
        and same_json(job["output_bytes"], len(expected))
        and same_json(job["output_limit_bytes"], LIMIT)
        and job["termination_reason"] == ("output_limit" if expected else None)
        and same_json(job["exit_code"], 124 if expected else 73),
        "Unexpected controller exit or job cleanup",
    )


def watchdog(raw: bytes) -> dict[str, Any]:
    start, end = map(strict_json, raw.splitlines())
    age = end["heartbeat_age_seconds"]
    elapsed = end["elapsed_seconds"]
    require(
        type(start["pid"]) is int
        and start["pid"] > 1
        and same_json(start["uid"], 0)
        and same_json(start["lease_seconds"], 360)
        and same_json(start["heartbeat_grace_seconds"], HEARTBEAT_GRACE_SECONDS)
        and end["reason"] == "heartbeat_expired"
        and HEARTBEAT_GRACE_SECONDS <= age <= elapsed < 60,
        "Expected heartbeat expiry before natural command exit",
    )
    return end


def read(path: Path, limit: int = 2 * 1024**2) -> bytes:
    if path.stat().st_size > limit:
        raise ValueError("Oversized qualification record")
    return path.read_bytes()


def native(directory: Path, label: str) -> bytes:
    (file,) = directory.glob(f"*-{label}.stdout.native")
    require(not read(file.with_name(file.name.replace(".stdout.", ".stderr."))), "Unexpected observer diagnostics")
    return read(file)


def worker_runtime(raw: bytes) -> dict[str, Any]:
    spec = strict_json(raw)
    require(
        isinstance(spec, dict)
        and spec.get("image_reference") == worker.IMAGE
        and same_json(spec.get("schema_version"), 1),
        "Expected the pinned worker runtime",
    )
    return spec


def monitor_streams(monitor: Path, count: int) -> dict[int, str]:
    """Require one numbered stdout/stderr pair per process, including empty streams."""
    names = {path.name for path in monitor.glob("*.native")}
    stems = {name.removesuffix(".stdout.native") for name in names if name.endswith(".stdout.native")}
    indexed = {int(stem[:3]): stem for stem in stems if re.fullmatch(r"[0-9]{3}-[a-z-]+", stem)}
    require(
        len(indexed) == len(stems) == count
        and indexed.keys() == set(range(1, count + 1))
        and names == {f"{stem}.{stream}.native" for stem in stems for stream in ("stdout", "stderr")},
        "Incomplete or unexpected monitor streams",
    )
    return indexed


def check_monitor(
    monitor: Path, stage: dict[str, Any], runtime: dict[str, Any], receipts: bytes
) -> tuple[dict[str, Any], dict[str, Any]]:
    identity, token = stage["container_id"], stage["token"]
    records = strict_json(receipts)
    require(isinstance(records, list) and len(records) >= 8, "Missing monitor receipts")
    streams = monitor_streams(monitor, len(records))
    prefix = records[0]["argv"][:5]
    require(
        prefix[:4] == [runtime["docker_cli"], "--host", runtime["endpoint"], "--config"],
        "Different observer runtime",
    )
    seen = []
    outputs = {}
    for number, row in enumerate(records, 1):
        command = row["argv"][5:]
        job = row["process"]
        require(
            row["argv"][:5] == prefix
            and job["windows_job"] is True
            and job["kill_on_close"] is True
            and job["assigned_before_resume"] is True
            and job["termination_reason"] is None
            and same_json(job["job_active_processes_after_cleanup"], 0),
            "Invalid monitor job",
        )
        stem = streams[number]
        data = read(monitor / f"{stem}.stdout.native")
        err = read(monitor / f"{stem}.stderr.native")
        label = stem[4:]
        if label in ("observe", "watchdog"):
            require(not err, "Unexpected observer diagnostics")
            outputs[label] = data
        require(same_json(job["output_bytes"], len(data) + len(err)), "Observer output size changed")
        if label == "image" and same_json(job["exit_code"], 1):
            require(command == ["image", "inspect", worker.IMAGE] and b"No such" in err, "Unexpected image error")
            seen.append("missing")
            continue
        if label == "inspect-container" and same_json(job["exit_code"], 1):
            require(
                command == ["container", "inspect", identity]
                and b"No such" in err
                and identity.encode() in err
                and strict_json(data or b"[]") == [],
                "Unexpected missing container",
            )
            seen.append("absent")
            continue
        require(same_json(job["exit_code"], 0), "Failed observer process")
        if label == "engine":
            require(
                command == ["info", "--format", "{{json .}} "] and strict_json(data)["ID"] == runtime["engine_id"],
                "Unexpected Docker engine",
            )
        elif label in ("image", "pulled-image"):
            (image,) = strict_json(data)
            require(
                command == ["image", "inspect", worker.IMAGE] and image["Id"] == stage["image_id"], "Unexpected image"
            )
        elif label == "pull-image":
            require(command == ["image", "pull", "--platform=linux/amd64", worker.IMAGE], "Unexpected image pull")
        elif label == "inspect-container":
            (container,) = strict_json(data)
            labels = container["Config"]["Labels"]
            require(
                command == ["container", "inspect", identity]
                and container["Id"] == identity
                and container["Image"] == stage["image_id"]
                and container["State"]["Running"] is True
                and container["HostConfig"]["AutoRemove"] is True
                and labels[DockerClient.owner_label] == token
                and labels[DockerClient.root_label] == stage["source_root_sha256"],
                "Wrong live container",
            )
        elif label == "observe":
            require(
                command == ["container", "exec", "--user=65534:65534", identity, "python", "-I", "-B", "-c", OBSERVE],
                "Wrong observation target",
            )
        elif label == "watchdog":
            require(command == ["container", "logs", "--follow", identity], "Wrong watchdog target")
        elif label in ("confirm-absence", "owned-identities"):
            selector = "id=" + identity if label == "confirm-absence" else f"label={DockerClient.owner_label}={token}"
            require(
                command == ["container", "ls", "--all", "--no-trunc", "--filter", selector, "--format", "{{.ID}}"]
                and not err,
                "Wrong absence check",
            )
            if data:
                require(
                    label == "owned-identities" and data.strip() == identity.encode(), "Unexpected container listing"
                )
                seen.append("removing")
                continue
        else:
            raise ValueError("Unexpected monitor operation")
        seen.append(label)
    if seen[1:4] == ["missing", "pull-image", "pulled-image"]:
        seen[1:4] = ["image"]
    require(
        seen[:5] == ["engine", "image", "inspect-container", "observe", "watchdog"]
        and all(label == "removing" for label in seen[5:-5])
        and seen[-5:] == ["owned-identities", "absent", "confirm-absence", "owned-identities", "owned-identities"],
        "Incomplete automatic removal",
    )
    return strict_json(outputs["observe"]), watchdog(outputs["watchdog"])


def case(path: Path, mode: str) -> dict[str, Any]:
    require(
        not any((path / name).exists() for name in ("result.json", "grade.json", "handoff.json", "grader")),
        "Interrupted run has a result",
    )
    original = read(path / "stage.json")
    stage = strict_json(original)
    identity = stage["container_id"]
    require(
        stage["stage"] == "started"
        and re.fullmatch("[0-9a-f]{64}", identity) is not None
        and re.fullmatch("[0-9a-f]{32}", stage["token"]) is not None
        and same_json(strict_json(read(path / "recovery.json")), {**stage, "stage": "closed"}),
        "Missing interrupted lease or recovery",
    )
    job = strict_json(read(path / "job.json"))
    check_job(job, mode, read(path / "stdout", LIMIT + 1), read(path / "stderr", LIMIT + 1))
    first = strict_json(native(path / "client", "observe"))
    runtime = read(path / "runtime.json")
    receipts = read(path / "monitor/processes.json")
    second, expired = check_monitor(path / "monitor", stage, worker_runtime(runtime), receipts)
    check_active(first)
    check_active(second)
    require(
        same_json(first, strict_json(read(path / "ready.json")))
        and all(
            all(a[k] == b[k] for k in ("pid", "parent", "start_ticks"))
            for a, b in zip(first["processes"], second["processes"], strict=True)
        ),
        "Different command after exit",
    )
    try:
        commands.read_capture(path)
    except ValueError as error:
        if str(error) != "Command worker did not close":
            raise
    else:
        raise ValueError("Incomplete worker was accepted")
    inputs = first.pop("inputs")
    second.pop("inputs")
    return {
        "inputs": inputs,
        "job": job,
        "observed_before": first,
        "observed_after": second,
        "expiry": expired,
        "lease_sha256": sha256(original),
        "container_sha256": sha256(identity.encode()),
        "runtime_sha256": sha256(runtime),
        "monitor_sha256": sha256(receipts),
        "submission_admitted": False,
        "grade": None,
    }


def reconcile(output: Path) -> dict[str, Any]:
    try:
        cases = {mode: case(output / mode, mode) for mode in MODES}
        require(len({c["container_sha256"] for c in cases.values()}) == len(MODES), "Reused worker container")
        require(len({c["runtime_sha256"] for c in cases.values()}) == 1, "Different worker runtimes")
    except (KeyError, AttributeError, IndexError, TypeError) as error:
        raise ValueError("Malformed shutdown evidence") from error
    files = (
        Path(__file__).name,
        "qualify_worker_commands.py",
        "qualify_worker_discovery.py",
        "_native_benchmark_runtime.py",
        "_windows_trial_process.py",
        "_windows_appcontainer.py",
        "_command_worker.py",
        *commands.SOURCES,
    )
    return dict(
        scope="offline_controller_loss",
        ok=True,
        model_inferences=0,
        complete_trial_boundary_qualified=False,
        client_version=worker.VERSION,
        image_reference=worker.IMAGE,
        cases=cases,
        source_sha256={f: sha256(Path(__file__).with_name(f).read_bytes()) for f in files},
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="New private directory under .venv")
    mode.add_argument("--check", type=Path, help="Replay existing local captures")
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--client-archive", type=Path)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.check and (args.runtime or args.client_archive):
        parser.error("--check uses only existing evidence")
    if args.output and not args.runtime:
        parser.error("--output requires --runtime")
    try:
        output = (args.check or args.output).resolve()
        if args.output:
            require(
                output.is_relative_to(worker.ROOT / ".venv") and not output.exists(), "Choose a new .venv directory"
            )
            runtime = read(args.runtime)
            worker_runtime(runtime)
            output.mkdir(parents=True)
            with TemporaryDirectory(dir=output) as temp:
                worker.prepare_client(Path(temp), args.client_archive, with_helper=True, with_bwrap=True)
                for mode in MODES:
                    measure(output / mode, Path(temp), mode, runtime)
        result = reconcile(output)
        if args.output:
            write_json(output / "result.json", result)
        else:
            require(same_json(result, strict_json(read(output / "result.json"))), "Stored shutdown report differs")
    except (OSError, ValueError, RuntimeError, tarfile.TarError, http.client.HTTPException) as error:
        print(json.dumps({"ok": False, "error": str(error)}) if args.json else str(error))
        return 1
    print(json.dumps(result, indent=2) if args.json else "Verified two interrupted workers and automatic removal")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
