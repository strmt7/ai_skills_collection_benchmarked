"""Restore a pinned SWE-bench PHP checkout separately for each run."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import BinaryIO

from _native_benchmark_runtime import DockerClient, sha256, write_json

# No interpreter injection into an image with no Python. The image supplies
# timeout, bash, tar and the test runner. Writes go to bounded temporary mounts.
TESTBED = "/testbed:rw,exec,nosuid,nodev,size=402653184,mode=0700,uid=65534,gid=65534"
TEMP = "/tmp:rw,noexec,nosuid,nodev,size=67108864,mode=1777"
SOURCE_PATH = re.compile(r"src/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_@-]+\.php")
EXPORT = """set -euo pipefail
cd /testbed
test "$(git -c safe.directory=/testbed rev-parse HEAD)" = "$1"
dirty=$(git -c safe.directory=/testbed status --porcelain --untracked-files=no)
test -z "$dirty"
if [ "${2-}" = sources ]; then
    git -c safe.directory=/testbed archive --format=tar "$1" -- src | gzip -1n
    exit
fi
tar --sort=name --numeric-owner --owner=0 --group=0 -cf - . | gzip -1n
"""
RUN = """set -euo pipefail
read_part() {
    head -c "$1" > "$2"
    echo "$3  $2" | sha256sum --status -c -
}
test "$(id -u)" = 65534
entries=$(ls -A /testbed)
test -z "$entries"
read_part "$2" /tmp/runner.sh "$3"
read_part "$4" /tmp/change.patch "$5"
cd /testbed
tar -xzf - --strip-components=1 --no-same-owner
test "$(git rev-parse HEAD)" = "$1"
dirty=$(git status --porcelain --untracked-files=no)
test -z "$dirty"
if [ -s /tmp/change.patch ]; then
    git -c core.autocrlf=false apply --check /tmp/change.patch
    git -c core.autocrlf=false apply /tmp/change.patch
fi
if [ "$#" -gt 5 ]; then
    shift 5
    for pair in "$@"; do
        echo "$pair" | sha256sum --status -c -
    done
fi
exec /bin/bash /tmp/runner.sh 2>&1
"""


def _command(client: DockerClient, token: str, seconds: int, args: list[str], stage: bool) -> list[str]:
    return [
        str(client.docker),
        "--host",
        client.endpoint,
        "--config",
        str(client.config),
        "container",
        "run",
        "--rm",
        "--label",
        client.owner_label + "=" + token,
        "--label",
        client.root_label + "=" + client.root_id,
        "--pull=never",
        "--platform=linux/amd64",
        "--init",
        "--read-only",
        "--network=none",
        "--security-opt=no-new-privileges",
        "--cap-drop=ALL",
        "--user=65534:65534",
        "--workdir=/tmp",
        "--cpus=1",
        "--memory=1g",
        "--memory-swap=1g",
        "--pids-limit=64",
        "--log-driver=none",
        "--no-healthcheck",
        "--tmpfs=" + TEMP,
        "--env=HOME=/tmp",
        "--entrypoint=/usr/bin/timeout",
        *(["--tmpfs=" + TESTBED, "--interactive"] if stage else []),
        client.reference,
        "-k",
        "2",
        str(seconds),
        "/bin/bash",
        "-c",
        RUN if stage else EXPORT,
        "control",
        *args,
    ]


def _remove_owned(client: DockerClient, token: str) -> None:
    for identity in client.ids(token):
        info = client.inspect(identity)
        if info is None:
            continue
        labels = info["Config"]["Labels"]
        if (
            labels.get(client.owner_label) != token
            or labels.get(client.root_label) != client.root_id
            or info["Image"] != client.image_id
        ):
            raise RuntimeError("Container ownership changed")
        client.run("remove-control", ["container", "rm", "--force", identity], missing=True)
    if client.ids(token):
        raise RuntimeError("Container cleanup incomplete")


def _execute(
    client: DockerClient, label: str, args: list[str], source: BinaryIO, target: BinaryIO, *, stage: bool
) -> None:
    token = uuid.uuid4().hex
    if client.ids(token):
        raise RuntimeError("Unexpected existing container")
    seconds = 1800 if stage else 90
    argv = _command(client, token, seconds, args, stage)
    try:
        with (client.output / f"{label}.stderr").open("xb") as stderr:
            process = client.run_owned(
                argv,
                cwd=client.root,
                stdin=source,
                stdout=target,
                stderr=stderr,
                timeout=seconds + 15,
                output_limit=(4 if stage else 64) * 1024**2,
                memory_limit=512 * 1024**2,
                process_limit=16,
                environment=client.environment,
            )
        write_json(client.output / f"{label}.process.json", process)
        if process["termination_reason"] or process["job_active_processes_after_cleanup"] or process["exit_code"]:
            raise RuntimeError("Native control did not complete")
    finally:
        _remove_owned(client, token)


def export_sources(client: DockerClient, base: str) -> Path:
    """Export tracked production sources only. No tests, working files or Git history."""
    if not re.fullmatch("[0-9a-f]{40}", base):
        raise ValueError("Expected a base commit")
    path = client.output / "sources.tar.gz"
    with open(os.devnull, "rb") as empty, path.open("xb") as target:
        _execute(client, "sources", [base, "sources"], empty, target, stage=False)
    return path


def _replay(
    client: DockerClient, base: str, script: bytes, patches: dict[str, bytes], checks: list[str]
) -> dict[str, Path]:
    if not re.fullmatch("[0-9a-f]{40}", base) or not script:
        raise ValueError("Missing publisher inputs")
    results = {}
    with (
        tempfile.TemporaryDirectory() as work,
        (Path(work) / "snapshot").open("x+b") as checkout,
        open(os.devnull, "rb") as empty,
    ):
        _execute(client, "snapshot", [base], empty, checkout, stage=False)
        if not 0 < checkout.tell() <= 64 * 1024**2:
            raise ValueError("Empty or excessive checkout")
        for label, patch in patches.items():
            path = client.output / f"{label}.log"
            with (Path(work) / "input").open("w+b") as packet, path.open("xb") as output:
                packet.write(script)
                packet.write(patch)
                checkout.seek(0)
                shutil.copyfileobj(checkout, packet)
                packet.seek(0)
                args = [base, str(len(script)), sha256(script), str(len(patch)), sha256(patch), *checks]
                _execute(client, label, args, packet, output, stage=True)
            results[label] = path
    return results


def controls(client: DockerClient, base: str, script: bytes, reference: bytes) -> dict[str, Path]:
    """Run the unchanged and reference controls in fresh environments."""
    if not reference:
        raise ValueError("Missing reference")
    return _replay(client, base, script, {"unchanged": b"", "reference": reference}, [])


def submission(client: DockerClient, base: str, script: bytes, patch: bytes, files: dict[str, bytes]) -> Path:
    """Check all edited bytes inside a fresh checkout before running the native evaluation."""
    if not files or not patch or any(not SOURCE_PATH.fullmatch(p) for p in files):
        raise ValueError("Missing or unexpected submission")
    checks = [f"{sha256(data)}  {path}" for path, data in sorted(files.items())]
    return _replay(client, base, script, {"submission": patch}, checks)["submission"]
