"""Set up and run the isolated, source-admitted Windows research crawler.

This product includes software developed by UncleCode (https://x.com/unclecode)
as part of the Crawl4AI project (https://github.com/unclecode/crawl4ai).
"""

from __future__ import annotations

import argparse
import http.client
import json
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _agent_tool_runtime as owned
import prepare_crawl4ai_source as source
import verify_crawl4ai_wheel as wheel
from _bootstrap_paths import checked_path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = "toolchains/crawl4ai"
BROWSER_PROBE = """import hashlib,importlib.metadata,json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
home=Path(sys.argv[1]).resolve()
with sync_playwright() as provider:
    executable=Path(provider.chromium.executable_path).resolve()
    if not executable.is_file() or not executable.is_relative_to(home/'browsers'):
        raise ValueError('Installed browser is missing or outside the owned provider home')
    raw=executable.read_bytes()
    print(json.dumps({'relative_executable':executable.relative_to(home).as_posix(),
                      'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),
                      'playwright_version':importlib.metadata.version('playwright')}))
"""


def script_command(interpreter: Path, name: str, *arguments: str | Path) -> list[str | Path]:
    return owned.script_command(ROOT, interpreter, name, *arguments)


def identity(root: Path) -> str:
    names = [
        INPUTS + "/" + name
        for name in [
            "source.json",
            "browser.json",
            "requirements.txt",
            "requirements-build.txt",
            "requirements-bootstrap.txt",
        ]
    ]
    return owned.input_identity(root, names)


def home_path(root: Path, selected: Path | None) -> Path:
    target = selected or root / ".venv/agent-tools" / ("crawl4ai-" + identity(root)[:16])
    return owned.home_path(root, target)


def require_interpreter() -> None:
    owned.require_interpreter((3, 13, 18))


def environment(home: Path) -> dict[str, str]:
    child = owned.profile_environment(
        home,
        {
            "NLTK_DATA": "nltk",
            "CRAWL4AI_BASE_DIRECTORY": "runtime-data",
            "CRAWL4_AI_BASE_DIRECTORY": "setup-data",
            "PLAYWRIGHT_BROWSERS_PATH": "browsers",
        },
    )
    child["CRAWL4AI_CHROMIUM_SANDBOX"] = "true"
    managed = ROOT / ".venv/agent-tools/automatic-crawl4ai"
    if home.parent == managed:
        owner = json.loads(checked_path(managed, "owner.json").read_bytes())
        expected = {"schema_version": 1, "purpose": "ai-skills-automatic-crawl4ai", "source_root": str(ROOT)}
        if owner != expected or type(owner["schema_version"]) is not int:
            raise ValueError("The shared package cache is not owned by this checkout")
        cache = checked_path(managed, "package-cache")
        cache.mkdir(exist_ok=True)
        child["PIP_CACHE_DIR"] = str(cache)
    return child


def phase(home: Path, name: str, arguments: list[str | Path], *, timeout: int = 600) -> dict[str, Any]:
    env = environment(home)
    env["SOURCE_DATE_EPOCH"] = str(json.loads((ROOT / INPUTS / "source.json").read_bytes())["source_date_epoch"])
    return owned.phase(ROOT, home, name, arguments, environment=env, timeout=timeout)


def installation_receipt(home: Path) -> dict[str, Any]:
    receipt_path = checked_path(home, "installation.json")
    if not receipt_path.is_file():
        raise ValueError("Provider setup is incomplete; run setup with a new --home to preserve failed diagnostics")
    receipt = json.loads(receipt_path.read_bytes())
    if (
        not isinstance(receipt, dict)
        or type(receipt.get("schema_version")) is not int
        or receipt["schema_version"] != 1
    ):
        raise ValueError("Provider installation receipt has an invalid schema")
    return receipt


def worker(home: Path, name: str) -> dict[str, Any]:
    return phase(
        home,
        name,
        script_command(home / "runtime/Scripts/python.exe", "crawl4ai_runtime.py", "--home", home, name),
    )


def wheel_filename(name: Any) -> str:
    if (
        not isinstance(name, str)
        or Path(name).name != name
        or "/" in name
        or "\\" in name
        or ":" in name
        or not name.endswith(".whl")
    ):
        raise ValueError("Provider receipt must select a wheel filename within its dedicated home")
    return name


def verify(home: Path) -> dict[str, Any]:
    receipt = installation_receipt(home)
    name = wheel_filename(receipt.get("wheel_name"))
    if receipt.get("input_identity") != identity(ROOT):
        raise ValueError("Provider inputs changed; run setup with a new dedicated home")
    pin = json.loads((ROOT / INPUTS / "source.json").read_bytes())
    if (
        receipt.get("provider_version") != pin["version"]
        or receipt.get("wheel_sha256") != pin["qualified_wheel_sha256"]
        or receipt.get("python_version") != "3.13.18"
    ):
        raise ValueError("Provider installation receipt differs from admitted runtime inputs")
    runtime = checked_path(home, "runtime/Scripts/python.exe")
    candidate = checked_path(home, "wheel/" + name)
    wheel.prepare(ROOT, candidate, home / "admission", check=True)
    checks = [
        phase(home, "pip-check", [runtime, "-I", "-m", "pip", "check"]),
        worker(home, "check-runtime"),
        worker(home, "check-browser"),
        phase(
            home,
            "installed-source",
            script_command(
                runtime,
                "verify_crawl4ai_wheel.py",
                "--wheel",
                candidate,
                "--stage",
                home / "admission",
                "--check",
                "--installed",
                "--json",
            ),
        ),
    ]
    browser = phase(home, "browser-probe", [runtime, "-I", "-c", BROWSER_PROBE, home], timeout=30)
    observed = json.loads((Path(browser["logs"]) / "stdout.log").read_bytes())
    if observed != receipt.get("browser"):
        raise ValueError("Installed browser executable changed; qualify a new provider home")
    checks.append(browser)
    return {"ok": True, "provider_version": pin["version"], "home": str(home), "checks": checks}


def download_archive(home: Path, pin: dict[str, Any]) -> Path:
    return owned.download_archive(home, pin)


def setup(home: Path) -> dict[str, Any]:
    if home.exists():
        return verify(home)
    home.mkdir(parents=True)
    pin = json.loads((ROOT / INPUTS / "source.json").read_bytes())
    archive = download_archive(home, pin)
    source.prepare(ROOT, archive, home / "source")
    steps = []
    steps.append(phase(home, "create-build", [sys.executable, "-I", "-m", "venv", home / "build"]))
    build = home / "build/Scripts/python.exe"
    steps.append(
        phase(
            home,
            "build-dependencies",
            [
                build,
                "-I",
                "-m",
                "pip",
                "install",
                "--require-hashes",
                "--only-binary=:all:",
                "-r",
                ROOT / INPUTS / "requirements-build.txt",
            ],
        )
    )
    steps.append(phase(home, "build-pip-check", [build, "-I", "-m", "pip", "check"]))
    steps.append(
        phase(
            home,
            "build-wheel",
            [
                build,
                "-I",
                "-B",
                "-m",
                "build",
                "--wheel",
                "--no-isolation",
                "--outdir",
                home / "wheel",
                home / "source",
            ],
        )
    )
    candidates = list((home / "wheel").glob("*.whl"))
    if len(candidates) != 1:
        raise ValueError("Build must produce exactly one wheel")
    candidate = candidates[0]
    wheel.prepare(ROOT, candidate, home / "admission")
    runtime = home / "runtime/Scripts/python.exe"
    steps.append(phase(home, "create-runtime", [sys.executable, "-I", "-m", "venv", home / "runtime"]))
    steps.append(
        phase(
            home,
            "bootstrap",
            [
                runtime,
                "-I",
                "-m",
                "pip",
                "install",
                "--require-hashes",
                "--only-binary=:all:",
                "-r",
                ROOT / INPUTS / "requirements-bootstrap.txt",
            ],
        )
    )
    steps.append(
        phase(
            home,
            "runtime-dependencies",
            [
                runtime,
                "-I",
                "-m",
                "pip",
                "install",
                "--require-hashes",
                "--only-binary=:all:",
                "--find-links",
                home / "wheel",
                "-r",
                home / "admission/requirements.txt",
            ],
        )
    )
    steps.append(phase(home, "runtime-pip-check", [runtime, "-I", "-m", "pip", "check"]))
    steps.append(worker(home, "check-runtime"))
    steps.append(
        phase(
            home,
            "installed-source",
            script_command(
                runtime,
                "verify_crawl4ai_wheel.py",
                "--wheel",
                candidate,
                "--stage",
                home / "admission",
                "--check",
                "--installed",
                "--json",
            ),
        )
    )
    steps.append(
        phase(
            home,
            "native-controls",
            [
                runtime,
                "-I",
                "-B",
                ROOT / "tools/check_crawl4ai_contracts.py",
                "--fixture-root",
                home / "controls-fixture",
                "--output",
                home / "controls.json",
            ],
        )
    )
    controls = json.loads((home / "controls.json").read_bytes())
    if controls.get("passed") is not True or len(controls.get("checks", [])) != 20:
        raise ValueError("All twenty native provider controls must pass")
    steps.append(phase(home, "browser-install", [runtime, "-I", "-m", "playwright", "install", "chromium"]))
    steps.append(worker(home, "check-browser"))
    steps.append(
        phase(
            home,
            "browser-controls",
            script_command(
                home / "runtime/Scripts/python.exe",
                "check_crawl4ai_browser.py",
                "--home",
                home,
                "--output",
                home / "browser-controls.json",
            ),
            timeout=120,
        )
    )
    browser = phase(home, "browser-probe", [runtime, "-I", "-c", BROWSER_PROBE, home], timeout=30)
    steps.append(browser)
    browser_identity = json.loads((Path(browser["logs"]) / "stdout.log").read_bytes())
    receipt = {
        "schema_version": 1,
        "input_identity": identity(ROOT),
        "provider_version": pin["version"],
        "python_version": platform.python_version(),
        "wheel_name": candidate.name,
        "wheel_sha256": source.digest(candidate.read_bytes()),
        "source_files_admitted": len(pin["runtime_files"]),
        "native_controls": len(controls["checks"]),
        "browser": browser_identity,
        "setup_implementation_sha256": source.digest(Path(__file__).read_bytes()),
        "steps": steps,
        "external_page_qualified": False,
        "agent_efficacy_claim": False,
    }
    with (home / "installation.json").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(receipt, indent=2) + "\n")
    return {
        "ok": True,
        "home": str(home),
        "provider_version": pin["version"],
        "native_controls": 20,
        "source_files_admitted": len(pin["runtime_files"]),
        "external_page_qualified": False,
    }


def build_parser() -> argparse.ArgumentParser:
    """Declare the isolated crawler operations.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the following inputs: Managed provider directory and the selected setup, check or public-document operation.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, help="Dedicated provider directory under this checkout's .venv")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="Build, admit and normally install the complete pinned provider graph")
    commands.add_parser("check", help="Verify existing source admission and installed dependency consistency")
    crawl = commands.add_parser("crawl", help="Capture one public HTTPS page with the mandatory strict research policy")
    crawl.add_argument("--url", required=True)
    crawl.add_argument("--output", type=Path, required=True, help="New native result under workspace .venv")
    crawl.add_argument("--metadata", type=Path, required=True, help="New metadata receipt under workspace .venv")
    crawl.add_argument("--check-robots", action="store_true", help="Enforce robots.txt for this capture")
    return parser


def execute(args: argparse.Namespace, home: Path, result: dict[str, Any]) -> dict[str, Any]:
    if args.command != "crawl":
        return result
    outputs = [home_path(ROOT, path) for path in [args.output, args.metadata]]
    if outputs[0] == outputs[1] or any(path.exists() for path in outputs):
        raise ValueError("Native result and metadata must be distinct new paths")
    for path in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
    arguments = script_command(
        home / "runtime/Scripts/python.exe",
        "crawl4ai_capture.py",
        "--url",
        args.url,
        "--output",
        outputs[0],
        "--metadata",
        outputs[1],
        "--home",
        home,
    )
    if args.check_robots:
        arguments.append("--check-robots")
    capture = phase(home, "capture", arguments, timeout=120)
    return {**result, "capture": capture, "output": str(outputs[0]), "metadata": str(outputs[1])}


def main(argv: list[str] | None = None) -> int:
    """Dispatch the selected managed Windows crawler operation.

    Parameters
    ----------
    argv : list[str] or None, optional
        Command arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero for success; one for a handled provider or operation failure.
        The command prints the operation result as JSON.

    Raises
    ------
    SystemExit
        If argparse displays help or rejects the normal command arguments.
    """
    args = build_parser().parse_args(argv)
    try:
        require_interpreter()
        home = home_path(ROOT, args.home)
        # Missing or invalid managed profiles are recovered by dev.ps1, which
        # holds the checkout lock and preserves the previous profile.
        result = setup(home) if args.command == "setup" else verify(home)
        result = execute(args, home, result)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, http.client.HTTPException) as error:
        result = {"ok": False, "errors": [str(error)]}
    print(json.dumps(result, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
