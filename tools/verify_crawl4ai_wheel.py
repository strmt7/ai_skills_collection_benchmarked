#!/usr/bin/env python3
"""Admit a reproducible Crawl4AI wheel and derive its complete hashed install lock."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

from _bootstrap_paths import checked_path
from prepare_crawl4ai_source import INPUTS, ROOT, digest, files, runtime_sources


def linux_profile(root: Path, *, source_pin: bytes | None = None) -> tuple[dict[str, Any], bytes]:
    """Read the Linux crawler profile bound to the exact source pin.

    Parameters
    ----------
    root : Path
        Collection checkout containing provider source and lock inputs.
    source_pin : bytes or None
        Exact source-pin bytes. None reads the checkout’s pin.

    Returns
    -------
    tuple of dict and bytes
        Verified Linux profile and its original file bytes.

    Raises
    ------
    ValueError
        If the profile version, platform or source-pin digest differs.
    """
    directory = root / INPUTS
    raw = (directory / "linux.json").read_bytes()
    profile = json.loads(raw)
    if source_pin is None:
        source_pin = (directory / "source.json").read_bytes()
    if (
        not isinstance(profile, dict)
        or type(profile.get("schema_version")) is not int
        or profile["schema_version"] != 1
        or profile.get("platform") != "linux-x86_64"
        or profile.get("source_pin_sha256") != digest(source_pin)
    ):
        raise ValueError("Linux crawler admission requires the qualified source pin")
    return profile, raw


def runtime_inputs(root: Path, *, linux_x86_64: bool) -> tuple[dict[str, Any], bytes]:
    """Derive the installation lock without building or accepting a wheel.

    Offline validation and wheel admission must use the same substitution.
    A change anywhere in the shared dependency lock needs a new Linux digest.
    """
    directory = root / INPUTS
    source_pin = (directory / "source.json").read_bytes()
    pin = json.loads(source_pin)
    profile = None
    if linux_x86_64:
        profile, _ = linux_profile(root, source_pin=source_pin)
        pin = pin | {"qualified_wheel_sha256": profile["qualified_wheel_sha256"]}
    # Retain public upstream coordinates in version-control for advisory services.
    # Only this generated install lock substitutes the admitted downstream wheel.
    lock = (directory / "requirements.txt").read_text(encoding="utf-8")
    if len(re.findall(r"(?im)^[ \t]*crawl4ai(?![\w.-])", lock)) != 1:
        raise ValueError("Expected one public Crawl4AI requirement")
    upstream = re.escape(pin["upstream_version"])
    pattern = rf"(?im)^crawl4ai=={upstream} --hash=sha256:[0-9a-f]{{64}}$"
    lock, count = re.subn(pattern, f"Crawl4AI=={pin['version']} --hash=sha256:{pin['qualified_wheel_sha256']}", lock)
    if count != 1:
        raise ValueError("public runtime lock must contain exactly one pinned upstream Crawl4AI record")
    install_lock = lock.encode("utf-8")
    if profile is not None and digest(install_lock) != profile["runtime_lock_sha256"]:
        raise ValueError("Linux crawler admission requires the qualified runtime lock")
    return pin, install_lock


def verify_wheel(root: Path, wheel: Path, *, linux_x86_64: bool = False) -> tuple[dict[str, Any], bytes]:
    """Verify a Crawl4AI wheel and derive the platform install lock.

    Parameters
    ----------
    root : Path
        Collection checkout containing provider source and lock inputs.
    wheel : Path
        Local provider wheel to verify against the pinned build.
    linux_x86_64 : bool
        Use the admitted Linux x86_64 pin when true.

    Returns
    -------
    tuple of dict and bytes
        Verified source pin and exact derived install lock.

    Raises
    ------
    ValueError
        If the supplied wheel, lock or admission inputs differ from their pins.
    """
    directory = root / INPUTS
    pin, install_lock = runtime_inputs(root, linux_x86_64=linux_x86_64)
    raw = wheel.read_bytes()
    if digest(raw) != pin["qualified_wheel_sha256"]:
        raise ValueError("wheel differs from qualified reproducible build")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names):
            raise ValueError("wheel contains duplicate members")
        actual = {
            name: digest(archive.read(name))
            for name in names
            if name.startswith("crawl4ai/") and not name.endswith("/")
        }
        if actual != runtime_sources(pin):
            raise ValueError("wheel runtime sources differ from source admission")
        for name, expected in (
            ("LICENSE", directory / "vendor/LICENSE"),
            ("CATALOG_BUILD_NOTICE.txt", directory / "CATALOG_BUILD_NOTICE.txt"),
        ):
            candidates = [item for item in names if item.endswith("/licenses/" + name)]
            if len(candidates) != 1 or archive.read(candidates[0]) != expected.read_bytes():
                raise ValueError("wheel license or attribution differs")
    return pin, install_lock


def installed_files(pin: dict[str, Any]) -> int:
    """Verify the installed Crawl4AI version and admitted source files.

    Parameters
    ----------
    pin : dict
        Admitted Crawl4AI version and runtime source digests.

    Returns
    -------
    int
        Number of installed source files verified.

    Raises
    ------
    ValueError
        If the supplied wheel, lock or admission inputs differ from their pins.
    """
    distribution = importlib.metadata.distribution("crawl4ai")
    if distribution.version != pin["version"]:
        raise ValueError("installed Crawl4AI version differs from admitted source build")
    for relative, expected in runtime_sources(pin).items():
        path = Path(str(distribution.locate_file(relative)))
        if not path.resolve().is_relative_to(Path(sys.prefix).resolve()) or digest(path.read_bytes()) != expected:
            raise ValueError(f"installed provider source differs: {relative}")
    return len(runtime_sources(pin))


def prepare(
    root: Path,
    wheel: Path,
    stage: Path,
    *,
    check: bool = False,
    installed: bool = False,
    linux_x86_64: bool = False,
) -> dict[str, Any]:
    """Create or verify the Crawl4AI wheel admission stage.

    Parameters
    ----------
    root : Path
        Collection checkout containing provider source and lock inputs.
    wheel : Path
        Local provider wheel to verify against the pinned build.
    stage : Path
        Dedicated admission directory under the checkout’s .venv.
    check : bool
        Read and verify a retained stage when true. Otherwise create a new stage.
    installed : bool
        Also verify the active interpreter’s installed provider source when true.
    linux_x86_64 : bool
        Use the admitted Linux x86_64 pin when true.

    Returns
    -------
    dict
        Admitted wheel identity and verified wheel and installed-source counts.

    Raises
    ------
    ValueError
        If the supplied wheel, lock or admission inputs differ from their pins.
    """
    root, stage = root.resolve(), stage.absolute()
    if stage == root / ".venv" or not stage.is_relative_to(root / ".venv"):
        raise ValueError("wheel admission stage must be under workspace .venv")
    stage = checked_path(root, stage.relative_to(root).as_posix())
    pin, lock = verify_wheel(root, wheel, linux_x86_64=linux_x86_64)
    sources_checked = installed_files(pin) if installed else 0
    metadata = {
        "schema_version": 1,
        "version": pin["version"],
        "wheel_sha256": pin["qualified_wheel_sha256"],
        "runtime_files": pin["runtime_files"],
        "runtime_lock_sha256": digest(lock),
    }
    outputs = {
        "requirements.txt": lock,
        "source-admission.json": (json.dumps(metadata, indent=2) + "\n").encode("utf-8"),
    }
    if not check:
        if stage.exists():
            raise ValueError("wheel admission stage already exists; refusing replacement")
        stage.mkdir(parents=True)
        for name, data in outputs.items():
            (stage / name).write_bytes(data)
    if not stage.is_dir() or files(stage) != {name: digest(data) for name, data in outputs.items()}:
        raise ValueError("wheel admission stage differs from pinned inputs")
    return {
        "ok": True,
        "version": pin["version"],
        "wheel_sha256": pin["qualified_wheel_sha256"],
        "wheel_runtime_files_checked": len(runtime_sources(pin)),
        "installed_source_files_checked": sources_checked,
        "dependencies_installed_by_this_tool": False,
        "agent_efficacy_scored": False,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the Crawl4AI wheel admission parser.

    Returns
    -------
    argparse.ArgumentParser
        Parser for wheel, platform, stage and installed-source options.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument(
        "--stage", type=Path, required=True, help="New workspace .venv directory for derived lock and admission"
    )
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--linux-x86-64", action="store_true", help="Use the qualified Linux x86_64 wheel and lock")
    parser.add_argument(
        "--installed", action="store_true", help="Also check every admitted installed runtime source file"
    )
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Validate the Crawl4AI wheel and report its admission.

    Parameters
    ----------
    argv : list of str or None
        Arguments to parse. None reads the process argument list.

    Returns
    -------
    int
        Zero when the wheel admission checks pass and one when the reported checks fail.
    """
    args = build_parser().parse_args(argv)
    try:
        result = prepare(
            ROOT,
            args.wheel,
            args.stage,
            check=args.check,
            installed=args.installed,
            linux_x86_64=args.linux_x86_64,
        )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        zipfile.BadZipFile,
        importlib.metadata.PackageNotFoundError,
    ) as exc:
        result = {"ok": False, "errors": [str(exc)]}
    print(json.dumps(result, indent=2) if args.json else result)
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
