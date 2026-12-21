"""Measure incremental C++ builds using a reviewed scaffold in a temporary project."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path, help="Directory with generate.py and templates/cpp.mk")
    return parser


def observe(skill: Path, project: Path) -> list[list[str | int | None]]:
    environment = os.environ.copy()
    for name in (
        "CC",
        "CXX",
        "CXXFLAGS",
        "CPPFLAGS",
        "LDLIBS",
        "LDFLAGS",
        "MAKEFLAGS",
        "MAKEFILES",
        "GNUMAKEFLAGS",
        "MFLAGS",
    ):
        environment.pop(name, None)

    def run(*args: str | Path) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(args, cwd=project, env=environment, capture_output=True, timeout=25)

    src = project / "src"
    src.mkdir()
    (src / "main.cpp").write_text("int other(); int main(){return other()+VALUE;}\n", encoding="ascii")
    (src / "extra.cc").write_text("int other(){return VALUE;}\n", encoding="ascii")
    run(sys.executable, "-B", skill / "generate.py", "--name", "demo").check_returncode()
    rows: list[list[str | int | None]] = []

    def record(label: str, *flags: str) -> None:
        build = run("make", "-j2", *flags)
        outcome = None if build.returncode else run(project / "build/demo").returncode
        rows.append(
            [label, build.returncode, outcome, build.stdout.count(b" -c "), build.stdout.count(b' -o "build/demo"')]
        )

    initial = "CPPFLAGS=-DVALUE=2"
    changed = "CPPFLAGS=-DVALUE=6"
    record("initial", initial)
    record("unchanged", initial)
    record("definition", changed)
    record("invalid linker", changed, "LDFLAGS=-Wl,--invalid-test-option")
    record("link only", changed, "LDFLAGS=-s")
    record("library change", changed, "LDFLAGS=-s", "LDLIBS=-lm")
    record("initial again", initial)
    record("compile failure", initial, "CXXFLAGS=-fflag-that-does-not-exist")
    record("restored", initial)
    record("stable", initial)
    return rows


def main(argv: list[str] | None = None) -> int:
    skill = build_parser().parse_args(argv).skill.resolve(strict=True)
    digest = hashlib.sha256((skill / "templates/cpp.mk").read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="flag check ") as tmp:
        rows = observe(skill, Path(tmp))
    print(json.dumps({"template": digest, "results": rows}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
