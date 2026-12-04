"""Qualify local skill discovery using the exact official client release."""

import argparse
import fcntl
import hashlib
import json
import os
import pwd
import runpy
import selectors
import signal
import subprocess
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

VERSION = "0.174.0"
COLLECTION_REVISION = "0bd596572511eb19336eddcd3f7a22bc9f9d5a59"
PREVIOUS_REPLAY_SHA256 = "00eb25e4c5791b2d264813b89bcbf27c38f32c3e0bae4777ed39c63460dc2ca6"
SOURCE_COMMIT = "2d42293d1d32079068f1e4ed8aa70fdbf146ec01"
ASSET_NAME = "codex-x86_64-unknown-linux-musl"
ASSET_URL = f"https://github.com/openai/codex/releases/download/rust-v{VERSION}/{ASSET_NAME}.tar.gz"
ASSET_LENGTH = 116702170
ASSET_SHA256 = "f724403204e9c42ce4d4f7d4a3de15b1d7aadb267cd0dd86e1f8d6e6da54aca1"
MAX_EXECUTABLE = 512 * 1024**2


class ArchiveInput:
    def __init__(self, response):
        self.response = response
        self.total = 0
        self.digest = hashlib.sha256()

    def read(self, count: int) -> bytes:
        data = self.response.read(count)
        self.total += len(data)
        if self.total > ASSET_LENGTH:
            raise ValueError("Release archive exceeds its recorded size")
        self.digest.update(data)
        return data


def admit(fd: int) -> tuple[int, str]:
    digest = hashlib.sha256()
    decoded = 0
    with urlopen(ASSET_URL, timeout=30) as response:
        final_host = response.url.split("/", 3)[2]
        assert response.url.startswith("https://") and final_host in {
            "release-assets.githubusercontent.com",
            "github.com",
            "objects.githubusercontent.com",
        }
        source = ArchiveInput(response)
        with tarfile.open(fileobj=source, mode="r|gz") as archive:
            member = archive.next()
            assert member is not None and member.name == ASSET_NAME and member.isfile()
            assert 0 < member.size <= MAX_EXECUTABLE
            with archive.extractfile(member) as executable, os.fdopen(os.dup(fd), "wb") as target:
                while block := executable.read(1024**2):
                    decoded += len(block)
                    assert decoded <= member.size
                    digest.update(block)
                    target.write(block)
            assert decoded == member.size and archive.next() is None
        while source.read(1024**2):
            pass
        assert source.total == ASSET_LENGTH and source.digest.hexdigest() == ASSET_SHA256
    os.fchmod(fd, 0o500)
    assert os.pread(fd, 4, 0) == b"\x7fELF"
    # Linux F_ADD_SEALS and F_GET_SEALS from the kernel fcntl UAPI.
    fcntl.fcntl(fd, 1033, 15)
    assert fcntl.fcntl(fd, 1034) == 15
    return decoded, digest.hexdigest()


def sandbox(state: Path, profile: Path) -> list[str]:
    home = pwd.getpwuid(os.getuid()).pw_dir
    return [
        "/usr/bin/bwrap",
        "--die-with-parent",
        "--unshare-net",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin:/bin",
        "--setenv",
        "LANG",
        "C.UTF-8",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "/usr/bin",
        "/bin",
        "--symlink",
        "/usr/lib",
        "/lib",
        "--symlink",
        "/usr/lib64",
        "/lib64",
        "--ro-bind",
        "/etc/passwd",
        "/etc/passwd",
        "--ro-bind",
        "/etc/group",
        "/etc/group",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--bind",
        str(state),
        str(state),
        "--bind",
        str(profile),
        home + "/.codex",
        "--chdir",
        str(state),
    ]


def client_command(base: list[str], fd: int, binary: Path, *args: str) -> list[str]:
    os.lseek(fd, 0, os.SEEK_SET)
    return [*base, "--perms", "0500", "--ro-bind-data", str(fd), str(binary), str(binary), *args]


def discovery(base: list[str], fd: int, binary: Path, state: Path, workspaces: list[Path], protocol_type) -> dict:
    command = client_command(base, fd, binary, "app-server", "--listen", "stdio://")
    with (state / "app-server.stderr").open("xb") as stderr:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr,
            pass_fds=(fd,),
            start_new_session=True,
        )
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                protocol = protocol_type(process, selector)
                protocol.send(
                    {
                        "id": 1,
                        "method": "initialize",
                        "params": {
                            "clientInfo": {"name": "portable-discovery-control", "version": "1.0.0"},
                        },
                    }
                )
                protocol.receive(1)
                protocol.send({"method": "initialized", "params": {}})
                protocol.send(
                    {
                        "id": 2,
                        "method": "skills/list",
                        "params": {
                            "cwds": [str(path) for path in workspaces],
                            "forceReload": True,
                        },
                    }
                )
                listed = protocol.receive(2)
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
        assert process.returncode == 0
    return listed


def replay(catalogue: Path, temporary_root: Path) -> dict:
    previous = "artifacts/research/2026-12-02/stable-client-discovery/reproduce.py"
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=catalogue, text=True, timeout=10).strip()
    if revision != COLLECTION_REVISION:
        raise ValueError("Use a checkout at the recorded collection revision")
    prior_source = (catalogue / previous).read_bytes()
    if hashlib.sha256(prior_source).hexdigest() != PREVIOUS_REPLAY_SHA256:
        raise ValueError("The archived discovery helper differs from its recorded bytes")
    helpers = runpy.run_path(str(catalogue / previous))
    cgroup = Path("/sys/fs/cgroup")
    memory_files = (cgroup / "memory.current", cgroup / "memory.max")
    if all(file.is_file() for file in memory_files):
        current, maximum = (file.read_text().strip() for file in memory_files)
        if maximum.isdecimal() and int(maximum) - int(current) < 1400 * 1024**2:
            raise ValueError("The isolated client control needs more available memory")
    with tempfile.TemporaryDirectory(prefix="released-codex-discovery-", dir=temporary_root) as path:
        state = Path(path)
        binary = state / "codex"
        profile = state / "profile"
        profile.mkdir(mode=0o700)
        base = sandbox(state, profile)
        outside = Path("/proc/self/ns/net").readlink()
        inner = subprocess.check_output(
            [*base, "/usr/bin/readlink", "/proc/self/ns/net"], text=True, timeout=10
        ).strip()
        assert inner.startswith("net:[") and inner != str(outside)
        maintained, baseline, unrelated = (
            state / name for name in ("Relocated maintained é", "Relocated baseline é", "Empty workspace")
        )
        unrelated.mkdir()
        reports = {
            "maintained": helpers["package"](catalogue, maintained, state / "maintained.zip", True),
            "baseline": helpers["package"](catalogue, baseline, state / "baseline.zip", False),
        }
        fd = os.memfd_create("qualified-codex-cli", os.MFD_ALLOW_SEALING)
        try:
            binary_size, binary_sha256 = admit(fd)
            actual_version = subprocess.check_output(
                client_command(base, fd, binary, "--version"), pass_fds=(fd,), text=True, timeout=15
            ).strip()
            assert actual_version == f"codex-cli {VERSION}", actual_version
            workspaces = [maintained, baseline, unrelated]
            listed = discovery(base, fd, binary, state, workspaces, helpers["Protocol"])
            rows = helpers["verify_workspaces"](listed, workspaces, unrelated)
        finally:
            os.close(fd)
    return {
        "release": VERSION,
        "source_revision": SOURCE_COMMIT,
        "release_asset_sha256": ASSET_SHA256,
        "launcher_sha256": binary_sha256,
        "launcher_bytes": binary_size,
        "native_methods": ["initialize", "initialized", "skills/list"],
        "network_isolated": True,
        "archives": reports,
        "workspaces": rows,
        "new_counted_model_attempts": 0,
    }


def main(argv: list[str] | None = None) -> int:
    """Reproduce the released client's local skill discovery controls.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments, with None using the process arguments.

    Returns
    -------
    int
        Zero when all discovery controls pass.
    """
    if not __debug__:
        raise RuntimeError("This replay requires verification assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", type=Path, required=True, help="Checkout at the recorded package revision")
    parser.add_argument("--temporary-root", type=Path, default=Path(tempfile.gettempdir()))
    args = parser.parse_args(argv)
    result = replay(args.collection.resolve(strict=True), args.temporary_root.resolve(strict=True))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
