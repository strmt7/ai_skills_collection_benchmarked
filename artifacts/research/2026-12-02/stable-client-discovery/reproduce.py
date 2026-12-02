"""Verify portable skill discovery through the released Codex app-server."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pwd
import selectors
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ASSET_SHA = "9f2e6e3cc1979d74c262aab702db9c1140d3c7480594e7bc02955544ccd24619"
CLIENT_SHA = "fd23df981d9e8453e0ce40dd40017ea0d171bc46d78e47dde3ce793ee31d9d63"
CLIENT_MEMBER = "codex-x86_64-unknown-linux-musl"
SKILLS = (
    "akin-ozer-cc-devops-skills-devops-skills-plugin-skills-makefile-generator-skill-md",
    "microsoft-skills-github-plugins-azure-sdk-python-skills-azure-cosmos-py-skill-md",
    "affaan-m-everything-claude-code-agents-skills-coding-standards-skill-md",
)


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def admit_client(asset: Path, binary: Path) -> None:
    if digest(asset) != ASSET_SHA:
        raise ValueError("The official 0.173.0 Linux x86_64 release archive digest differs")
    with tarfile.open(asset, "r:gz") as archive:
        members = archive.getmembers()
        if len(members) != 1 or members[0].name != CLIENT_MEMBER or not members[0].isfile():
            raise ValueError("The release archive lacks the exact native executable")
        stream = archive.extractfile(members[0])
        assert stream is not None
        with stream, binary.open("xb") as target:
            shutil.copyfileobj(stream, target)
    if digest(binary) != CLIENT_SHA:
        raise ValueError("The released executable digest differs")
    binary.chmod(0o700)


def package(root: Path, workspace: Path, output: Path, maintained: bool) -> dict:
    command = [sys.executable, "-B", str(root / "tools/package_skills.py")]
    identifiers = [value for skill in SKILLS for value in ("--skill", skill)]
    flags = ["--maintained"] if maintained else []
    exported = json.loads(
        subprocess.check_output(
            [*command, "export", *flags, *identifiers, "--output", str(output)],
            cwd=root,
            timeout=60,
        )
    )
    extracted = json.loads(
        subprocess.check_output(
            [*command, "extract", str(output), "--destination", str(workspace)],
            cwd=root,
            timeout=60,
        )
    )
    assert exported == extracted
    return exported


class Protocol:
    def __init__(self, process, selector):
        self.process = process
        self.selector = selector
        self.buffer = b""
        self.total = 0

    def send(self, message):
        self.process.stdin.write((json.dumps(message) + "\n").encode())
        self.process.stdin.flush()

    def receive(self, identity):
        deadline = time.monotonic() + 20
        while True:
            while b"\n" not in self.buffer:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not self.selector.select(remaining):
                    raise TimeoutError(f"Local app server did not finish request {identity}")
                block = os.read(self.process.stdout.fileno(), 65536)
                self.total += len(block)
                if not block or self.total > 2 * 1024**2:
                    raise ValueError(f"Invalid local app server response for request {identity}")
                self.buffer += block
            line, self.buffer = self.buffer.split(b"\n", 1)
            message = json.loads(line)
            if message.get("id") == identity:
                if "result" not in message:
                    raise ValueError(message.get("error"))
                return message["result"]


def skill_list(state: Path, binary: Path, workspaces: list[Path]) -> dict:
    bwrap = shutil.which("bwrap")
    if bwrap is None:
        raise ValueError("Linux bubblewrap is required for an isolated local app-server control")
    account_home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    profile = state / "profile"
    profile.mkdir(mode=0o700)
    command = [
        bwrap,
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
        "/",
        "/",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--dir",
        "/dev/shm",
        "--tmpfs",
        str(account_home),
        "--dir",
        str(account_home / ".codex"),
        "--bind",
        str(state),
        str(state),
        "--bind",
        str(profile),
        str(account_home / ".codex"),
        "--chdir",
        str(state),
        str(binary),
        "app-server",
        "--listen",
        "stdio://",
    ]
    with (state / "app-server.stderr").open("xb") as stderr:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr,
            start_new_session=True,
        )
        try:
            assert process.stdin is not None and process.stdout is not None
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                protocol = Protocol(process, selector)
                protocol.send(
                    {
                        "id": 1,
                        "method": "initialize",
                        "params": {"clientInfo": {"name": "ai-skills-discovery-fixture", "version": "1.0.0"}},
                    }
                )
                protocol.receive(1)
                protocol.send({"method": "initialized", "params": {}})
                protocol.send(
                    {
                        "id": 2,
                        "method": "skills/list",
                        "params": {"cwds": [str(path) for path in workspaces], "forceReload": True},
                    }
                )
                listed = protocol.receive(2)
        finally:
            if process.stdin is not None:
                process.stdin.close()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
        assert process.returncode == 0
    return listed


def verify_workspaces(listed: dict, expected_workspaces: list[Path], unrelated: Path) -> list:
    seen = set()
    results = []
    for entry in listed["data"]:
        cwd = Path(entry["cwd"])
        assert cwd in expected_workspaces and cwd not in seen and entry["errors"] == []
        seen.add(cwd)
        assert not (cwd / ".git").exists()
        local = [row for row in entry["skills"] if Path(row["path"]).is_relative_to(cwd / ".agents/skills")]
        routes = {row["path"]: row for row in local}
        assert len(routes) == len(local)
        expected = set()
        if cwd != unrelated:
            manifest = json.loads((cwd / "package-manifest.json").read_bytes())
            expected = {
                str(cwd / name)
                for name in manifest["files"]
                if name.startswith(".agents/skills/") and name.endswith("/SKILL.md")
            }
        assert set(routes) == expected
        discovered = []
        for path, row in sorted(routes.items()):
            actual = Path(path)
            assert actual.is_file() and row["name"] == actual.parent.name and row["enabled"] is True
            discovered.append({"name": row["name"], "path": actual.relative_to(cwd).as_posix(), "enabled": True})
        results.append(
            {"workspace": cwd.name, "entries": discovered, "workspace_errors": 0, "git_directory_present": False}
        )
    assert seen == set(expected_workspaces)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-archive", type=Path, required=True)
    parser.add_argument("--collection", type=Path, default=ROOT)
    parser.add_argument("--temporary-root", type=Path)
    parser.add_argument("--native-output", type=Path, help="New output for the full native skills/list result")
    args = parser.parse_args()
    root = args.collection.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="skill-discovery-", dir=args.temporary_root) as directory:
        state = Path(directory).resolve(strict=True)
        binary = state / "codex"
        admit_client(args.client_archive, binary)
        maintained = state / "Relocated maintained é"
        baseline = state / "Relocated baseline é"
        unrelated = state / "Unrelated workspace"
        unrelated.mkdir()
        maintained_report = package(root, maintained, state / "maintained.zip", True)
        baseline_report = package(root, baseline, state / "baseline.zip", False)
        workspaces = [maintained, baseline, unrelated]
        native = skill_list(state, binary, workspaces)
        rows = verify_workspaces(native, workspaces, unrelated)
        raw = (json.dumps(native, indent=2, ensure_ascii=False) + "\n").encode()
        if args.native_output is not None:
            with args.native_output.open("xb") as file:
                file.write(raw)
        result = {
            "release": "0.173.0",
            "release_asset_sha256": ASSET_SHA,
            "launcher_sha256": CLIENT_SHA,
            "native_methods": ["initialize", "initialized", "skills/list"],
            "network_isolated": True,
            "native_result_sha256": hashlib.sha256(raw).hexdigest(),
            "archives": {"maintained": maintained_report, "baseline": baseline_report},
            "workspaces": rows,
        }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
