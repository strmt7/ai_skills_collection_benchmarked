"""Run model-free Codex inventory controls inside a disposable benchmark lease."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

INPUT = Path("/tmp/benchmark-inputs")
HOME = Path("/workspace/home")
PROFILE = Path("/workspace/profile")
PROJECT = Path("/workspace/project")
COMMON_OPTIONS = (
    "skills.bundled.enabled=false",
    "skills.include_instructions=false",
    "features.memories=false",
    "features.plugins=false",
    "features.apps=false",
    "features.daemon_auto_start=false",
    "features.multi_agent=false",
    "features.browser_use=false",
    "features.computer_use=false",
    "features.skill_search=false",
    "features.skill_mcp_dependency_install=false",
)
OPTIONS = (*COMMON_OPTIONS, 'web_search="disabled"')


def environment() -> dict[str, str]:
    return {"HOME": str(HOME), "CODEX_HOME": str(PROFILE), "PATH": os.defpath, "LANG": "C.UTF-8"}


def discover(phase: str, *, env: dict[str, str] | None = None) -> None:
    """Start a fresh client for each listing. The outer job limits time and output."""
    options = [arg for option in OPTIONS for arg in ("-c", option)]
    argv = [str(INPUT / "codex"), *options, "app-server", "--stdio"]
    with subprocess.Popen(
        argv, cwd=PROJECT, env=env or environment(), stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as client:
        try:
            if client.stdin is None or client.stdout is None:
                raise RuntimeError("Client pipes unavailable")
            writer, reader = client.stdin, client.stdout

            def send(message: dict[str, Any]) -> None:
                writer.write(json.dumps(message).encode() + b"\n")
                writer.flush()

            def receive(identifier: int) -> None:
                for _ in range(32):
                    line = reader.readline(1024**2)
                    if not line.endswith(b"\n"):
                        raise ValueError("Missing or oversized discovery response")
                    print(json.dumps({"phase": phase, "reply": line.decode()}), flush=True)
                    if json.loads(line).get("id") == identifier:
                        return
                raise ValueError("Discovery exceeded the notification budget")

            info = {"name": "trial-qualification", "version": "1"}
            send({"id": 1, "method": "initialize", "params": {"clientInfo": info}})
            receive(1)
            send({"method": "initialized", "params": {}})
            send({"id": 2, "method": "skills/list", "params": {"cwds": [str(PROJECT)], "forceReload": True}})
            receive(2)
            writer.close()
            if client.wait(8):
                raise RuntimeError("Native inventory process failed")
        finally:
            if client.poll() is None:
                client.kill()


def fixture(root: Path, name: str) -> Path:
    path = root / "skills" / name / "SKILL.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        f"---\nname: {name}\ndescription: Check fixture {name}.\n---\nInventory control.\n", encoding="utf-8"
    )
    return path


def admit_clean_inputs() -> None:
    """Measure the bare worker before creating a home or launching a client."""
    inventory = {}
    for path in INPUT.iterdir():
        if path.is_symlink() or not path.is_file():
            raise ValueError("Expected only regular client and probe files")
        with path.open("rb") as stream:
            inventory[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    print(json.dumps(inventory, sort_keys=True), flush=True)


def main() -> None:
    """Measure all four roots, remove the controls and test the complete package."""
    if (
        Path(__file__).resolve() != INPUT / "worker.py"
        or os.name != "posix"
        or getattr(os, "getuid", lambda: None)() != 65534
    ):
        raise RuntimeError("Run through the disposable discovery controller")
    if sys.argv[1:] in ([], ["--clean"]):
        if len(sys.argv) > 1:
            admit_clean_inputs()
        for directory in (HOME, PROFILE, PROJECT, PROJECT / ".git"):
            directory.mkdir()
        discover("empty")
        if len(sys.argv) > 1:
            return
    elif len(sys.argv) == 2 or (len(sys.argv) == 3 and sys.argv[2] == "--clean"):
        sys.path.insert(0, str(INPUT))
        from _worker_prompt_probe import exercise

        exercise(INPUT, PROJECT, environment(), COMMON_OPTIONS, sys.argv[1], clean=len(sys.argv) == 3)
        return
    else:
        raise ValueError("Unexpected worker arguments")
    outside = fixture(HOME / ".agents", "outside-user")
    discover("outside")
    outside.unlink()
    files = [
        fixture(PROFILE, "profile-slot"),
        fixture(PROJECT / ".agents", "project-slot"),
        fixture(PROJECT / ".codex", "layer-slot"),
    ]
    discover("fixtures")
    for path in files:
        path.unlink()
    shutil.rmtree(PROJECT / ".codex")
    shutil.rmtree(PROJECT / ".agents")
    discover("reset")
    shutil.copytree(INPUT / "package", PROJECT, dirs_exist_ok=True)
    discover("installed")
    discover("repeat")
    shutil.rmtree(PROJECT)
    (PROJECT / ".git").mkdir(parents=True)
    discover("removed")


if __name__ == "__main__":
    main()
