"""Build the pinned Linux Crawl4AI wheel in a new workspace stage."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any


def build(args: argparse.Namespace) -> dict[str, Any]:
    """Build and admit one pinned wheel in a new local stage.

    Parameters
    ----------
    args : argparse.Namespace
        Source archive, new stage, trusted uv, optional cache and offline mode.

    Returns
    -------
    dict[str, Any]
        Successful wheel, source and lock identities, file count and diagnostics path.

    Raises
    ------
    ValueError
        If the selected platform, interpreter, inputs or built payload differ from the pins.
    OSError
        If an input, stage or build output cannot be accessed.
    """
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("Crawl4AI wheel preparation requires Linux x86_64")
    import prepare_crawl4ai_source as source
    import verify_crawl4ai_wheel as wheel
    from _catalog_publication import checked_path
    from _provider_launch import admit_owner, write_json
    from setup_crawl4ai_linux import ROOT, Crawler, native_environment, setup_lock

    inputs = ROOT / "toolchains/crawl4ai"
    pin = json.loads((inputs / "source.json").read_bytes())
    profile, _ = wheel.linux_profile(ROOT)
    if sys.implementation.name != "cpython" or sys.version.split()[0] != profile["python_version"]:
        raise ValueError(f"Crawl4AI wheel preparation requires CPython {profile['python_version']}")
    archive = args.archive.resolve(strict=True)
    if not archive.is_file() or archive.stat().st_size != pin["archive_bytes"]:
        raise ValueError("Source archive size differs from the upstream pin")
    stage = args.stage.absolute()
    workspace = ROOT / ".venv"
    if stage == workspace or not stage.is_relative_to(workspace):
        raise ValueError("Choose a new build stage inside the checkout's .venv directory")
    stage = checked_path(ROOT, stage.relative_to(ROOT).as_posix())
    uv = args.uv.resolve(strict=True)
    stage.mkdir(mode=0o700, parents=True)
    with setup_lock(checked_path(stage, "setup.lock")) as guard:
        admit_owner(stage, ROOT, "crawl4ai-linux-wheel")
        diagnostics = checked_path(stage, "operations")
        diagnostics.mkdir(mode=0o700)
        runner = Crawler(stage, diagnostics, guard)
        prepared = source.prepare(ROOT, archive, stage / "source")
        write_json(checked_path(stage, "prepared-source.json"), prepared)
        build_lock = checked_path(stage, "requirements-build.txt")
        lock_bytes = (inputs / "requirements-build.txt").read_bytes()
        build_lock.write_bytes(lock_bytes)
        environment = native_environment(stage)
        environment["SOURCE_DATE_EPOCH"] = str(pin["source_date_epoch"])
        cache = args.uv_cache or checked_path(stage, "uv-cache")
        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        environment["UV_CACHE_DIR"] = str(cache.resolve(strict=True))
        release = json.loads((ROOT / "toolchains/bootstrap/manifest.json").read_bytes())["uv"]["version"]
        observed = runner.phase("uv-version", [uv, "--version"], environment, timeout=10)
        if observed.read_text(encoding="utf-8").split()[:2] != ["uv", release]:
            raise ValueError(f"Crawl4AI wheel preparation requires uv {release}")
        build_home = checked_path(stage, "build")
        runner.phase(
            "create-build-environment",
            [sys.executable, "-I", "-B", "-m", "venv", "--copies", "--without-pip", build_home],
            environment,
        )
        python = build_home / "bin/python"
        options = [uv, "--no-config", *(["--offline"] if args.offline else [])]
        runner.phase(
            "install-build-dependencies",
            [
                *options,
                "pip",
                "sync",
                "--require-hashes",
                "--only-binary=:all:",
                "--no-python-downloads",
                "--link-mode",
                "copy",
                "--default-index",
                "https://pypi.org/simple",
                "--python",
                python,
                build_lock,
            ],
            environment,
            timeout=600,
        )
        runner.phase("build-pip-check", [*options, "pip", "check", "--python", python], environment)
        output = checked_path(stage, "wheels")
        runner.phase(
            "build-wheel",
            [python, "-I", "-B", "-m", "build", "--wheel", "--no-isolation", "--outdir", output, stage / "source"],
            environment,
            timeout=180,
        )
        candidates = sorted(output.glob("*.whl"))
        if len(candidates) != 1:
            raise ValueError("Pinned source must produce one wheel")
        candidate = candidates[0]
        admitted, lock = wheel.verify_wheel(ROOT, candidate, linux_x86_64=True)
        if (inputs / "requirements-build.txt").read_bytes() != lock_bytes or build_lock.read_bytes() != lock_bytes:
            raise ValueError("Pinned build dependencies changed during wheel preparation")
        runner.verify_inputs()
        return {
            "ok": True,
            "wheel": str(candidate),
            "wheel_sha256": admitted["qualified_wheel_sha256"],
            "archive_sha256": prepared["archive_sha256"],
            "build_lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
            "runtime_lock_sha256": hashlib.sha256(lock).hexdigest(),
            "runtime_files": len(admitted["runtime_files"]),
            "diagnostics": str(diagnostics),
        }


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``build_crawl4ai_wheel_linux.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="Exact pinned upstream source archive")
    parser.add_argument("--stage", required=True, type=Path, help="A new stage under the checkout's .venv directory")
    parser.add_argument("--uv", type=Path, default=Path(shutil.which("uv") or "uv"))
    parser.add_argument("--uv-cache", type=Path)
    parser.add_argument("--offline", action="store_true", help="Use the complete cached build dependency graph")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Build and verify the pinned Linux crawler wheel.

    Parameters
    ----------
    argv : list[str] or None, optional
        Command arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero for a successful build; one for a handled build or input failure.
        The command prints the operation result as JSON.

    Raises
    ------
    SystemExit
        If argparse displays help or rejects the normal command arguments.
    """
    parser = build_parser()
    try:
        result = build(parser.parse_args(argv))
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        SyntaxError,
        tarfile.TarError,
        subprocess.SubprocessError,
    ) as error:
        result = {"ok": False, "errors": [str(error)]}
    print(json.dumps(result, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
