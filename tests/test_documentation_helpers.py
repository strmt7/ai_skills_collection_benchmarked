"""Exercise the documentation helpers through their installed command interface."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "included/improved/skills"
DECLARATIONS = SKILLS / "docs-from-code-current/scripts/declarations.py"
SCRIPTS = SKILLS / "claude-md-generator-current/scripts/check_scripts.py"
LIMIT = 1024 * 1024


def invoke(directory: Path, tool: Path, data: bytes | None, expected: int, *args: str) -> dict[str, object]:
    source = directory / "private input"
    if data is not None:
        source.write_bytes(data)
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(tool), source.name, *args],
        cwd=directory,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == expected
    assert not result.stderr
    assert b"private" not in result.stdout
    assert not (directory / "marker").exists()
    report: dict[str, object] = json.loads(result.stdout)
    if expected == 2 and "--also" not in args:
        assert set(report) == {"error"}
    return report


def test_declaration_shapes(tmp_path: Path) -> None:
    source = b"""open("marker", "w")
@private
async def read(x: int, y='private', /, z=2, *rest: str, k, v=None, **options) -> str:
    def hidden(): pass
class Private:
    def method(self): pass
def read(*, field, other=False): pass
"""
    assert invoke(tmp_path, DECLARATIONS, source, 0) == {
        "declarations": [
            {
                "line": 3,
                "name": "read",
                "async": True,
                "parameters": "x, y=..., /, z=..., *rest, k, v=..., **options",
                "decorated": True,
            },
            {"line": 7, "name": "read", "async": False, "parameters": "*, field, other=...", "decorated": False},
        ]
    }


@pytest.mark.parametrize(
    "source",
    [
        b"def private(",
        b"def private(a, a): pass",
        b"return 1",
        b"def private(): break",
        rb'def private(x="bad\q"): pass',
        b"def private():\n    if 1 is 2: pass",
        b"(" * 500 + b")" * 500,
    ],
    ids=["syntax", "duplicate", "return", "break", "escape", "literal-identity", "deep"],
)
def test_invalid_module_is_never_reported_as_documentable(tmp_path: Path, source: bytes) -> None:
    invoke(tmp_path, DECLARATIONS, source, 2)


def test_manifest_positions_and_exact_names(tmp_path: Path) -> None:
    manifest = b'{"scripts":{"test":"echo private > marker","lint":null,"build":"  "}}'
    assert invoke(tmp_path, SCRIPTS, manifest, 1, "test", "Test", "lint", "build", "test") == {
        "declared": [1, 5],
        "missing": [2],
        "invalid": [3, 4],
    }


@pytest.mark.parametrize(
    ("cases", "exit_code"),
    [
        (("valid", "valid"), 0),
        (("valid", "partial", "valid"), 1),
        (("valid", "bad", "valid"), 2),
        (("valid", "absent", "valid"), 2),
        (("partial", "absent"), 2),
        (("absent", "partial"), 2),
    ],
    ids=["all-declared", "missing-and-invalid", "bad-object", "missing-file", "unreadable-last", "unreadable-first"],
)
def test_compare_explicit_package_manifests(tmp_path: Path, cases: tuple[str, ...], exit_code: int) -> None:
    manifests = {
        "valid": b'{"scripts":{"check":"echo private > marker","build":"ok"}}',
        "partial": b'{"scripts":{"build":null}}',
        "bad": b"[]",
        "absent": None,
    }
    args = ["check", "build"]
    for position, case in enumerate(cases[1:], 2):
        name = f"private package {position}"
        data = manifests[case]
        if data is not None:
            (tmp_path / name).write_bytes(data)
        args.extend(("--also", name))
    report = invoke(tmp_path, SCRIPTS, manifests[cases[0]], exit_code, *args)
    assert set(report) == {"manifests"}
    results = report["manifests"]
    assert isinstance(results, list)
    for case, result in zip(cases, results, strict=True):
        if case == "valid":
            assert result == {"declared": [1, 2], "missing": [], "invalid": []}
        elif case == "partial":
            assert result == {"declared": [], "missing": [1], "invalid": [2]}
        else:
            assert set(result) == {"error"}


@pytest.mark.parametrize(
    "data",
    [
        b'{"scripts":{"x":"private","x":"other"}}',
        b'{"scripts":{},"scripts":{}}',
        b'{"scripts":null}',
        b'{"value":NaN}',
        b"[]",
        b"[" * 4000 + b"]" * 4000,
    ],
    ids=["duplicate-name", "duplicate-scripts", "null", "nonfinite", "array", "deep"],
)
def test_bad_manifest(tmp_path: Path, data: bytes) -> None:
    invoke(tmp_path, SCRIPTS, data, 2, "x")


@pytest.mark.parametrize(
    ("tool", "content", "args"),
    [(DECLARATIONS, b"#", ()), (SCRIPTS, b'{"scripts":{"x":"private"}}', ("x",))],
)
def test_input_limits(tmp_path: Path, tool: Path, content: bytes, args: tuple[str, ...]) -> None:
    valid = (b"\xef\xbb\xbf" + content).ljust(LIMIT)
    invoke(tmp_path, tool, None, 2, *args)
    invoke(tmp_path, tool, valid, 0, *args)
    invoke(tmp_path, tool, valid + b" ", 2, *args)
    invoke(tmp_path, tool, b"\xff", 2, *args)
