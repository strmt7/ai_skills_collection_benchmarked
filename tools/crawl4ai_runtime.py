"""Admit the complete isolated crawler graph and native browser payloads."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import stat
import sys
import sysconfig
from pathlib import Path
from typing import Any, cast

import _bootstrap_doctor as doctor
import verify_crawl4ai_wheel as wheel
from _bootstrap_paths import checked_path
from prepare_crawl4ai_source import ROOT, digest


def check_runtime(home: Path, *, linux_x86_64: bool = False) -> dict[str, Any]:
    """Verify the owned provider interpreter and installed graph.

    Parameters
    ----------
    home : Path
        Owned crawler profile containing the runtime and admitted requirements.
    linux_x86_64 : bool, optional
        Select the qualified Linux profile instead of the Windows profile.

    Returns
    -------
    dict[str, Any]
        Number of admitted source files and installed runtime distributions.

    Raises
    ------
    ValueError
        If the observed interpreter, runtime or lock differs from the qualified profile.
    """
    runtime = checked_path(home, "runtime").resolve()
    if Path(sys.prefix).resolve() != runtime:
        raise ValueError("Run this worker only in its owned crawler runtime")
    requirements = home / "admission/requirements.txt"
    packages = runtime / "Lib/site-packages"
    expected_python = "3.13.18"
    interpreter_name = "Windows x64"
    source_pin = (ROOT / "toolchains/crawl4ai/source.json").read_bytes()
    if linux_x86_64:
        profile, _ = wheel.linux_profile(ROOT, source_pin=source_pin)
        interpreter_name = "Linux x86_64"
        expected_python = profile["python_version"]
        if sys.platform != "linux" or platform.machine().lower() not in {"x86_64", "amd64"}:
            raise ValueError("Linux crawler admission requires a native Linux x86_64 host")
        if sys.implementation.name != "cpython":
            raise ValueError("Linux crawler admission requires CPython")
        requirements = checked_path(home, "admission/requirements.txt")
        if digest(requirements.read_bytes()) != profile["runtime_lock_sha256"]:
            raise ValueError("Linux crawler runtime lock differs from the qualified profile")
        packages = Path(sysconfig.get_path("purelib")).resolve()
        if not packages.is_relative_to(runtime):
            raise ValueError("Linux crawler packages must be inside the owned runtime")
    pin = json.loads(source_pin)
    count = wheel.installed_files(pin)
    observation = doctor.observation(packages, [requirements], ["crawl4ai"], require_package_imports=linux_x86_64)
    if observation["python"] != expected_python or observation["bits"] != 64 or observation["isolated"] != 1:
        raise ValueError(f"Crawler runtime differs from its qualified {interpreter_name} interpreter")
    return {
        "source_files_admitted": count,
        "runtime_distributions": len(cast(list[tuple[str, str]], observation["packages"])),
    }


def browser_inventory(directory: Path) -> dict[str, tuple[str, int, bool]]:
    inventory = {}

    def fail(error: OSError) -> None:
        raise error

    for parent, directories, names in os.walk(directory, followlinks=False, onerror=fail):
        relative = Path(parent).relative_to(directory)
        for name in directories:
            checked_path(directory, (relative / name).as_posix())
        for name in names:
            member = (relative / name).as_posix()
            path = checked_path(directory, member)
            info = path.stat()
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(f"Browser payload contains a special file: {member}")
            with path.open("rb") as stream:
                sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
            inventory[member] = (sha256, info.st_size, bool(info.st_mode & 0o111))
    return inventory


def check_browser(home: Path, *, linux_x86_64: bool = False) -> dict[str, Any]:
    """Verify the installed browser payload against its selected pin.

    Parameters
    ----------
    home : Path
        Owned crawler profile containing its browser files.
    linux_x86_64 : bool, optional
        Select the qualified Linux browser profile instead of the Windows profile.

    Returns
    -------
    dict[str, Any]
        Admitted file count, browser version and exact pin digest.

    Raises
    ------
    ValueError
        If the driver, browser inventory or file identities differ from the pin.
    """
    if linux_x86_64:
        profile, data = wheel.linux_profile(ROOT)
        pin = profile["browser"]
    else:
        data = (ROOT / "toolchains/crawl4ai/browser.json").read_bytes()
        pin = json.loads(data)
    if importlib.metadata.version(pin["driver"]) != pin["driver_version"]:
        raise ValueError("Browser driver differs from the qualified payload pin")
    if linux_x86_64:
        driver = importlib.metadata.distribution(pin["driver"])
        registry = Path(str(driver.locate_file("playwright/driver/package/browsers.json"))).resolve()
        if (
            not registry.is_relative_to(Path(sys.prefix).resolve())
            or digest(registry.read_bytes()) != pin["registry_sha256"]
        ):
            raise ValueError("Browser driver registry differs from the qualified Linux payload pin")
    browser = checked_path(home, "browsers")
    expected = {record["path"]: record for record in pin["files"]}
    observed = {}
    for directory, markers in pin["directories"].items():
        payload = checked_path(browser, directory)
        for name, (sha256, size, executable) in browser_inventory(payload).items():
            if name in markers:
                if size:
                    raise ValueError("Native installer marker must be empty")
                continue
            observed[directory + "/" + name] = (sha256, size, executable)
    if set(observed) != set(expected):
        raise ValueError("Installed browser payload inventory differs from the qualified pin")
    for name, (sha256, size, executable) in observed.items():
        if (
            sha256 != expected[name]["sha256"]
            or size != expected[name]["bytes"]
            or (linux_x86_64 and executable != expected[name]["executable"])
        ):
            raise ValueError("Installed browser payload differs: " + name)
    return {
        "browser_files_admitted": len(observed),
        "browser_version": pin["chromium_version"],
        "browser_pin_sha256": digest(data),
    }


def build_parser() -> argparse.ArgumentParser:
    """Declare the crawler runtime and browser inventory checks.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the following inputs: Owned provider directory, platform profile and check operation.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, required=True)
    parser.add_argument("--linux-x86-64", action="store_true", help="Check the qualified Linux x86_64 profile")
    parser.add_argument("command", choices=["check-runtime", "check-browser"])
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the requested crawler runtime or browser check.

    Parameters
    ----------
    argv : list[str] or None, optional
        Command arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero after a successful check. Check failures propagate to the caller.
        The command prints the operation result as JSON.

    Raises
    ------
    SystemExit
        If argparse displays help or rejects the normal command arguments.
    """
    args = build_parser().parse_args(argv)
    operation = check_runtime if args.command == "check-runtime" else check_browser
    print(json.dumps(operation(args.home, linux_x86_64=args.linux_x86_64), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
