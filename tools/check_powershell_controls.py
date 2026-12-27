"""Run the original Windows shell controls with separate startup and case deadlines."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from _windows_trial_process import run_owned

SOURCE = Path(__file__).resolve().parents[1] / "benchmarks/dependency-regressions/verification_powershell.py"
DIGEST = "2c17256f0e0c0280c12cac603efc70e3e7a02b746f26f1fd47a01640e5571149"
HOSTS = {"windows_powershell": "powershell.exe", "powershell": "pwsh.exe"}
STARTUP_SECONDS = 90
CASE_SECONDS = 20


class ControlFailure(Exception):
    """Public diagnostic independent of the child's output."""


def fixtures() -> tuple[dict[str, str], dict[str, tuple[int, str]]]:
    """Reuse the source-bound cases without executing the historical process launcher."""
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected shell controls")
    values = {
        target.id: ast.literal_eval(node.value)
        for node in ast.parse(raw).body
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name) and target.id in {"CASES", "EXPECTED"}
    }
    cases, expected = values["CASES"], values["EXPECTED"]
    if not cases or cases.keys() != expected.keys():
        raise ValueError("Control cases and expected outcomes differ")
    return cases, expected


def invoke(executable: str, folder: Path, label: str, script: str | None) -> tuple[int, str, int]:
    command = [executable, "-NoLogo", "-NoProfile", "-NonInteractive"]
    if script is None:
        command.extend(["-Command", "$PSVersionTable.PSVersion.ToString()"])
        timeout = STARTUP_SECONDS
    else:
        path = folder / f"{label}.ps1"
        path.write_text(script, encoding="utf-8", newline="\n")
        command.extend(["-File", str(path)])
        timeout = CASE_SECONDS
    env = {
        **os.environ,
        "CONTROL_PYTHON": sys.executable,
        "CONTROL_OUTPUT": str(folder / "producer-output.txt"),
        "CONTROL_MISSING": str(folder / "not-present"),
    }
    with (
        open(os.devnull, "rb") as empty,
        (folder / f"{label}.out").open("x+b") as output,
        (folder / f"{label}.err").open("x+b") as errors,
    ):
        start = time.monotonic()
        result = run_owned(
            command,
            cwd=folder,
            stdin=empty,
            stdout=output,
            stderr=errors,
            timeout=timeout,
            environment=env,
            output_limit=65536,
        )
        elapsed = round(1000 * (time.monotonic() - start))
        if (
            not result["assigned_before_resume"]
            or not result["kill_on_close"]
            or result["job_active_processes_after_cleanup"]
        ):
            raise ControlFailure("unverified cleanup")
        if result["termination_reason"] == "timeout":
            raise ControlFailure(f"timeout after {timeout}s")
        if result["termination_reason"]:
            raise ControlFailure("resource limit")
        if errors.seek(0, os.SEEK_END):
            raise ControlFailure("unexpected stderr")
        output.seek(0)
        return result["exit_code"], output.read().decode().strip(), elapsed


def verify() -> dict[str, Any]:
    cases, expected = fixtures()
    engines: dict[str, Any] = {}
    errors = []
    for name, command in HOSTS.items():
        executable = shutil.which(command)
        if not executable:
            errors.append(f"{name}: unavailable")
            continue
        row: dict[str, Any] = {"cases": {}}
        engines[name] = row
        stage = "startup"
        try:
            with tempfile.TemporaryDirectory(prefix="shell-control-") as directory:
                folder = Path(directory).resolve()
                code, version, elapsed = invoke(executable, folder, stage, None)
                row["startup_ms"] = elapsed
                if code or not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version):
                    errors.append(f"{name}: invalid version response")
                    continue
                row["version"] = version
                for stage, script in cases.items():
                    code, text, elapsed = invoke(executable, folder, stage, script)
                    matched = (code, text) == expected[stage]
                    row["cases"][stage] = {"matched": matched, "elapsed_ms": elapsed}
                    if not matched:
                        errors.append(f"{name}/{stage}: unexpected result")
        except ControlFailure as exc:
            errors.append(f"{name}/{stage}: {exc}")
        except (OSError, RuntimeError, ValueError) as exc:
            errors.append(f"{name}/{stage}: {type(exc).__name__}")
    return {"ok": not errors, "controls_sha256": DIGEST, "engines": engines, "errors": errors}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = verify()
    except (OSError, SyntaxError, ValueError, KeyError) as exc:
        report = {"ok": False, "errors": [f"Invalid fixtures: {type(exc).__name__}"]}
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print("All PowerShell controls passed." if report["ok"] else "\n".join(report["errors"]))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
