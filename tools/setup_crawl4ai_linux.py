"""Install and verify a Linux Crawl4AI profile from its pinned wheel and browser cache."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import _agent_tool_runtime as owned
import crawl4ai_tool
import verify_crawl4ai_wheel as wheel
from _bootstrap_paths import checked_path
from _linux_provider_process import MEMORY_LIMIT, run
from _provider_launch import admit_owner, write_json
from setup_cocoindex_linux import NETWORK_SETTINGS, setup_lock

ROOT = Path(__file__).resolve().parents[1]
PURPOSE = "crawl4ai-linux"
# Chromium reserves virtual address space for its address pools.
CHROMIUM_ADDRESS_SPACE_LIMIT = 4 * 1024**4
INPUTS = [
    "toolchains/bootstrap/manifest.json",
    *(
        f"toolchains/crawl4ai/{name}"
        for name in (
            "linux.json",
            "source.json",
            "requirements.txt",
            "CATALOG_BUILD_NOTICE.txt",
            "vendor/LICENSE",
        )
    ),
    *(
        f"tools/{name}.py"
        for name in (
            "setup_crawl4ai_linux",
            "crawl4ai_tool",
            "crawl4ai_runtime",
            "crawl4ai_capture",
            "prepare_crawl4ai_source",
            "verify_crawl4ai_wheel",
            "_agent_tool_runtime",
            "_linux_provider_process",
            "_provider_launch",
            "_bootstrap_paths",
            "_bootstrap_doctor",
            "setup_cocoindex_linux",
        )
    ),
]
BROWSER_PROBE = """import json, runpy, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
probe = runpy.run_path(sys.argv[1])["browser_evidence"]
home = Path(sys.argv[2])
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True, chromium_sandbox=True, args=["--disable-gpu"])
    try:
        page = browser.new_page(accept_downloads=False)
        page.goto("about:blank", timeout=10000)
        disclosed = page.evaluate("navigator.webdriver")
        if disclosed is not True:
            raise ValueError("The live browser is hiding automation")
        result = {"browser_version": browser.version, "automation_disclosed": disclosed, **probe(home)}
    finally:
        browser.close()
print(json.dumps(result))
"""


def managed_base(path: Path) -> Path:
    absolute = path.absolute()
    if not absolute.name:
        raise ValueError("Select a dedicated crawler profile directory")
    return checked_path(Path(absolute.anchor), absolute.relative_to(absolute.anchor).as_posix())


def native_environment(profile: Path) -> dict[str, str]:
    environment = crawl4ai_tool.environment(profile)
    environment.update(
        {key: value for key, value in os.environ.items() if key.lower() in NETWORK_SETTINGS | {"node_extra_ca_certs"}}
    )
    environment.update(
        TMPDIR=str(checked_path(profile, "temporary")),
        XDG_CACHE_HOME=str(checked_path(profile, "xdg/cache")),
        XDG_CONFIG_HOME=str(checked_path(profile, "xdg/config")),
        XDG_DATA_HOME=str(checked_path(profile, "profile/.local/share")),
        CRAWL4AI_NO_CLOUD_NOTICE="1",
        LITELLM_LOCAL_MODEL_COST_MAP="True",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        UV_NO_PROGRESS="1",
    )
    return environment


class Crawler:
    def __init__(self, base: Path, diagnostics: Path, guard: int) -> None:
        self.base = base
        self.diagnostics = diagnostics
        self.guard = guard
        self.identity = owned.input_identity(ROOT, INPUTS)
        self.profile, _ = wheel.linux_profile(ROOT)

    def phase(
        self,
        name: str,
        command: list[str | Path],
        environment: dict[str, str],
        *,
        timeout: int = 120,
        memory: int = MEMORY_LIMIT,
    ) -> Path:
        log = checked_path(self.diagnostics, name + ".log")
        with log.open("xb") as stream:
            result = run(
                [str(value) for value in command],
                ROOT,
                environment,
                stream,
                timeout=timeout,
                memory_limit=memory,
                guard_fd=self.guard,
            )
        write_json(checked_path(self.diagnostics, name + ".json"), result)
        if result["exit_code"] != 0 or result["termination_reason"] is not None:
            raise ValueError(f"{name} failed. Native diagnostics are in {log}")
        return log

    def verify_inputs(self) -> None:
        if owned.input_identity(ROOT, INPUTS) != self.identity:
            raise ValueError("Crawler setup inputs changed during verification")

    def active(self, raw: bytes) -> Path:
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("Active crawler profile must be an object")
        name = value.get("profile")
        if (
            type(value.get("schema_version")) is not int
            or value["schema_version"] != 1
            or value.get("identity") != self.identity
            or not isinstance(name, str)
            or re.fullmatch(r"profile-[0-9a-f]{12}", name) is None
        ):
            raise ValueError("Active crawler profile differs from its setup inputs")
        home = checked_path(self.base, name)
        if value.get("profile_home") != str(home):
            raise ValueError("Recreate the crawler runtime at its new location")
        return home

    def verify(self, profile: Path, *, prefix: str = "verify") -> dict[str, Any]:
        python = checked_path(profile, "runtime/bin/python")
        environment = native_environment(profile)
        records = {}
        for check in ("runtime", "browser"):
            result = self.phase(
                f"{prefix}-{check}",
                owned.script_command(
                    ROOT,
                    python,
                    "crawl4ai_runtime.py",
                    "--home",
                    profile,
                    "--linux-x86-64",
                    f"check-{check}",
                ),
                environment,
            )
            records[check] = json.loads(result.read_bytes())
        self.verify_inputs()
        return {"ok": True, "home": str(profile), "identity": self.identity, **records}

    def install(self, args: argparse.Namespace) -> Path:
        if args.wheel is None:
            raise ValueError("A fresh setup needs the qualified Linux wheel")
        if args.offline and args.browser_cache is None:
            raise ValueError("A fresh offline setup needs the pinned headless browser cache")
        source_wheel = args.wheel.resolve(strict=True)
        python = args.python.absolute()
        uv = args.uv.resolve(strict=True)
        pin, requirements = wheel.verify_wheel(ROOT, source_wheel, linux_x86_64=True)
        profile = checked_path(self.base, "profile-" + uuid.uuid4().hex[:12])
        profile.mkdir(mode=0o700)
        environment = native_environment(profile)
        cache = args.uv_cache or checked_path(self.base, "uv-cache")
        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        environment["UV_CACHE_DIR"] = str(cache.resolve(strict=True))
        release = json.loads((ROOT / "toolchains/bootstrap/manifest.json").read_bytes())["uv"]["version"]
        uv_version = self.phase("uv-version", [uv, "--version"], environment, timeout=10)
        if uv_version.read_text(encoding="utf-8").split()[:2] != ["uv", release]:
            raise ValueError(f"Linux Crawl4AI setup requires uv {release}")
        self.phase(
            "python-version",
            [
                python,
                "-I",
                "-B",
                "-c",
                "import sys; assert sys.implementation.name == 'cpython' and sys.version.split()[0] == sys.argv[1]",
                self.profile["python_version"],
            ],
            environment,
            timeout=10,
        )
        admission = checked_path(profile, "admission")
        admission.mkdir()
        lock = admission / "requirements.txt"
        lock.write_bytes(requirements)
        wheel_home = checked_path(profile, "wheel")
        wheel_home.mkdir()
        copied_wheel = wheel_home / f"crawl4ai-{pin['version']}-py3-none-any.whl"
        shutil.copyfile(source_wheel, copied_wheel)
        wheel.verify_wheel(ROOT, copied_wheel, linux_x86_64=True)
        options = [uv, "--no-config", *(["--offline"] if args.offline else [])]
        self.phase(
            "create-runtime",
            [python, "-I", "-B", "-m", "venv", "--copies", "--without-pip", profile / "runtime"],
            environment,
        )
        runtime = profile / "runtime/bin/python"
        self.phase(
            "install-locked-runtime",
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
                "--find-links",
                wheel_home,
                "--python",
                runtime,
                lock,
            ],
            environment,
            timeout=600,
        )
        self.phase("pip-check", [*options, "pip", "check", "--python", runtime], environment)
        if args.browser_cache is None:
            self.phase(
                "install-browser",
                [runtime, "-I", "-B", "-m", "playwright", "install", "--only-shell", "chromium"],
                environment,
                timeout=600,
            )
        else:
            source_browser = args.browser_cache.resolve(strict=True)
            for name in self.profile["browser"]["directories"]:
                source = checked_path(source_browser, name)
                target = checked_path(profile, f"browsers/{name}")
                shutil.copytree(source, target, symlinks=True)
        return profile

    def probe_browser(self, profile: Path) -> dict[str, Any]:
        python = checked_path(profile, "runtime/bin/python")
        result = self.phase(
            "launch-browser",
            [python, "-I", "-B", "-c", BROWSER_PROBE, ROOT / "tools/crawl4ai_capture.py", profile],
            native_environment(profile),
            timeout=30,
            memory=CHROMIUM_ADDRESS_SPACE_LIMIT,
        )
        observed = json.loads(result.read_bytes())
        if observed["browser_version"] != self.profile["browser"]["chromium_version"]:
            raise ValueError("The live browser version differs from the admitted profile")
        return observed

    def capture(self, profile: Path, args: argparse.Namespace) -> dict[str, Any]:
        arguments = owned.script_command(
            ROOT,
            checked_path(profile, "runtime/bin/python"),
            "crawl4ai_capture.py",
            "--home",
            profile,
            "--url",
            args.url,
            "--output",
            args.output.absolute(),
            "--metadata",
            args.metadata.absolute(),
        )
        if args.check_robots:
            arguments.append("--check-robots")
        result = self.phase(
            "public-capture",
            arguments,
            native_environment(profile),
            timeout=90,
            memory=CHROMIUM_ADDRESS_SPACE_LIMIT,
        )
        return json.loads(result.read_bytes())


def execute(args: argparse.Namespace) -> dict[str, Any]:
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("Crawl4AI setup requires Linux x86_64")
    base = managed_base(args.home)
    guard_path = checked_path(base, "setup.lock")
    if (
        base.exists()
        and not checked_path(base, "owner.json").exists()
        and any(path.name != "setup.lock" for path in base.iterdir())
        and not guard_path.exists()
    ):
        raise ValueError("Refusing to adopt an unowned crawler profile directory")
    if args.operation != "setup" and not base.is_dir():
        raise ValueError("Set up the Linux crawler before using its profile")
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    with setup_lock(guard_path) as guard:
        admit_owner(base, ROOT, PURPOSE)
        diagnostics = checked_path(base, "operations/" + uuid.uuid4().hex[:12])
        diagnostics.mkdir(mode=0o700, parents=True)
        crawler = Crawler(base, diagnostics, guard)
        pointer = checked_path(base, "active.json")
        recovered = False
        if pointer.exists():
            previous = None
            try:
                previous = pointer.read_bytes()
                profile = crawler.active(previous)
                result = crawler.verify(profile)
            except (OSError, ValueError, KeyError, TypeError) as error:
                if args.operation != "setup":
                    raise
                if previous is not None:
                    with checked_path(diagnostics, "rejected-active.native").open("xb") as stream:
                        stream.write(previous)
                write_json(checked_path(diagnostics, "rejected-active.json"), {"failure": str(error)})
                recovered = True
            else:
                result.update(installed=False, diagnostics=str(diagnostics))
                if args.operation == "crawl":
                    result["capture"] = crawler.capture(profile, args)
                return result
        if args.operation != "setup":
            raise ValueError("Set up the Linux crawler before using its profile")
        profile = crawler.install(args)
        result = crawler.verify(profile, prefix="admit")
        browser = crawler.probe_browser(profile)
        crawler.verify_inputs()
        write_json(
            pointer,
            {"schema_version": 1, "identity": crawler.identity, "profile": profile.name, "profile_home": str(profile)},
        )
        return {
            **result,
            "browser_launch": browser,
            "installed": True,
            "recovered_previous_profile": recovered,
            "diagnostics": str(diagnostics),
        }


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``setup_crawl4ai_linux.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=ROOT / ".venv/agent-tools/crawl4ai-linux")
    operations = parser.add_subparsers(dest="operation", required=True)
    setup = operations.add_parser("setup", help="Install or verify the pinned profile")
    setup.add_argument("--wheel", type=Path)
    setup.add_argument("--browser-cache", type=Path)
    setup.add_argument("--python", type=Path, default=Path(sys.executable))
    setup.add_argument("--uv", type=Path, default=Path(shutil.which("uv") or "uv"))
    setup.add_argument("--uv-cache", type=Path)
    setup.add_argument("--offline", action="store_true")
    operations.add_parser("check", help="Verify the active runtime and browser files")
    capture = operations.add_parser("crawl", help="Capture an explicit public document using the active profile")
    capture.add_argument("--url", required=True)
    capture.add_argument("--output", type=Path, required=True)
    capture.add_argument("--metadata", type=Path, required=True)
    capture.add_argument("--check-robots", action="store_true", help="Enforce robots.txt for this capture")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Dispatch the selected Linux crawler profile operation.

    Parameters
    ----------
    argv : list[str] or None, optional
        Command arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero for success; one for a handled setup, verification or capture failure.
        The command prints the operation result as JSON.

    Raises
    ------
    SystemExit
        If argparse displays help or rejects the normal command arguments.
    """
    parser = build_parser()
    try:
        result = execute(parser.parse_args(argv))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result = {"ok": False, "errors": [str(error)]}
    print(json.dumps(result, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
