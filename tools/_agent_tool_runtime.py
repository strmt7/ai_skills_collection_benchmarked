"""Shared checkout-owned process, cache and transport boundaries for agent tools."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import platform
import sys
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from _bootstrap_paths import checked_path
from _windows_owned_python import run_python

EXECUTE = "import subprocess,sys; raise SystemExit(subprocess.call(sys.argv[1:],stdin=subprocess.DEVNULL))"
SCRIPT = """import runpy,sys
from pathlib import Path
script=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(script.parent))
sys.argv=sys.argv[1:]
runpy.run_path(str(script),run_name='__main__')
"""


def script_command(root: Path, interpreter: Path, name: str, *arguments: str | Path) -> list[str | Path]:
    """Build an isolated command for a checkout tool script.

    Parameters
    ----------
    root : Path
        Checkout containing the tools directory.
    interpreter : Path
        Qualified Python executable for the command.
    name : str
        Script name relative to the tools directory.
    *arguments : str or Path
        Values forwarded to the script's command arguments.

    Returns
    -------
    list of str or Path
        Interpreter and command arguments, ready for subprocess execution.
    """
    return [interpreter, "-I", "-B", "-c", SCRIPT, root / "tools" / name, *arguments]


def input_identity(root: Path, names: list[str]) -> str:
    """Fingerprint declared inputs independently of checkout line endings.

    Parameters
    ----------
    root : Path
        Checkout containing the declared inputs.
    names : list of str
        Repository-relative paths whose bytes determine the identity.

    Returns
    -------
    str
        SHA-256 of the sorted path-to-digest map after CRLF-to-LF normalization.

    Raises
    ------
    OSError
        If any declared input cannot be read.
    """
    records = {name: hashlib.sha256((root / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for name in names}
    return hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()


def home_path(root: Path, target: Path) -> Path:
    """Validate a dedicated checkout-owned provider directory.

    Parameters
    ----------
    root : Path
        Checkout containing the isolated provider cache.
    target : Path
        Selected cache path. Relative paths resolve from the current directory.

    Returns
    -------
    Path
        Checked absolute path below the checkout's .venv directory.

    Raises
    ------
    ValueError
        If the path selects the shared .venv itself, crosses a link, or leaves
        the isolated checkout directory.
    """
    target = target.absolute()
    if target == root / ".venv" or not target.is_relative_to(root / ".venv"):
        raise ValueError("Provider home must be a dedicated directory under this checkout's .venv")
    return checked_path(root, target.relative_to(root).as_posix())


def require_interpreter(expected: tuple[int, int, int] = (3, 13, 17)) -> None:
    """Require the selected native CPython version on Windows x64.

    Parameters
    ----------
    expected : tuple of int
        Required major, minor and micro version.

    Raises
    ------
    ValueError
        If the current platform, architecture, implementation or version differs.
    """
    if (
        sys.platform != "win32"
        or platform.machine().upper() not in {"AMD64", "X86_64"}
        or sys.implementation.name != "cpython"
        or sys.version_info[:3] != expected
    ):
        version = ".".join(str(part) for part in expected)
        raise ValueError(f"Run this Windows x64 provider launcher with its qualified CPython {version}")


def profile_environment(home: Path, extra_paths: dict[str, str]) -> dict[str, str]:
    """Build an isolated child environment for the Windows provider.

    Parameters
    ----------
    home : Path
        Checked provider directory that owns the child paths.
    extra_paths : dict of str to str
        Additional child environment variables mapped to relative directories.

    Returns
    -------
    dict of str to str
        Allowed platform variables and checkout-owned profile, cache and
        temporary paths, with explicit provider settings.

    Raises
    ------
    OSError
        If an owned child directory cannot be created.
    ValueError
        If a declared child path is invalid.
    """
    allowed = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT"}
    child = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    paths = {
        "HOME": "profile",
        "USERPROFILE": "profile",
        "APPDATA": "profile/AppData/Roaming",
        "LOCALAPPDATA": "profile/AppData/Local",
        "TEMP": "temporary",
        "TMP": "temporary",
        "PIP_CACHE_DIR": "pip-cache",
        **extra_paths,
    }
    for key, relative in paths.items():
        path = checked_path(home, relative)
        path.mkdir(parents=True, exist_ok=True)
        child[key] = str(path)
    child.update(
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONNOUSERSITE="1",
        PYTHONSAFEPATH="1",
        PYTHON_DOTENV_DISABLED="1",
        PYTHONHASHSEED="0",
        PIP_CONFIG_FILE="nul",
        PIP_DISABLE_PIP_VERSION_CHECK="1",
        PIP_NO_INPUT="1",
        DO_NOT_TRACK="1",
        LITELLM_TELEMETRY="False",
        HF_HUB_DISABLE_TELEMETRY="1",
        TOKENIZERS_PARALLELISM="false",
    )
    return child


def phase(
    root: Path, home: Path, name: str, arguments: list[str | Path], *, environment: dict[str, str], timeout: int = 600
) -> dict[str, Any]:
    """Run one bounded provider command and retain its native diagnostics.

    Parameters
    ----------
    root : Path
        Working directory for the supervised process.
    home : Path
        Provider profile that owns the phase logs.
    name : str
        Phase label used in the log directory and process receipt.
    arguments : list of str or Path
        Executable and its arguments. Isolated Python commands launched with
        a leading -I receive -B in the interpreter option prefix.
    environment : dict of str to str
        Explicit child environment.
    timeout : int, default=600
        Maximum process duration in seconds.

    Returns
    -------
    dict
        Native process receipt, phase name and log directory.

    Raises
    ------
    ValueError
        If the command fails or leaves processes running after cleanup.
    OSError
        If the phase logs or process receipt cannot be written.
    """
    if arguments[1:2] == ["-I"] and arguments[2:3] != ["-B"]:
        arguments = [*arguments[:2], "-B", *arguments[2:]]
    directory = checked_path(home, "logs/" + name + "-" + uuid.uuid4().hex)
    directory.mkdir(parents=True)
    with (directory / "stdout.log").open("xb") as stdout, (directory / "stderr.log").open("xb") as stderr:
        status, receipt = run_python(
            sys.executable,
            EXECUTE,
            [str(value) for value in arguments],
            cwd=root,
            environment=environment,
            stdout=stdout,
            stderr=stderr,
            timeout=timeout,
            output_limit=16 * 1024 * 1024,
        )
    receipt.update(exit_code=status, phase=name)
    (directory / "process.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
    if status != 0 or receipt["active_processes_after_cleanup"] != 0:
        raise ValueError(f"{name} failed (exit {status}); native diagnostics: {directory}")
    return {"phase": name, "logs": str(directory), **receipt}


def download_archive(home: Path, pin: dict[str, Any]) -> Path:
    """Download and verify the source archive admitted by a provider pin.

    Parameters
    ----------
    home : Path
        Provider profile that owns the response receipt and archive.
    pin : dict
        Declared archive_url, archive_bytes and archive_sha256 values.

    Returns
    -------
    Path
        Local path to the exact pinned archive.

    Raises
    ------
    ValueError
        If the source URL, response status, size or digest is invalid.
    OSError
        If the HTTPS transfer or writing its diagnostics fails.
    """
    parts = urlsplit(pin["archive_url"])
    if (
        parts.scheme != "https"
        or parts.netloc != "files.pythonhosted.org"
        or not parts.path.startswith("/packages/")
        or parts.query
        or parts.fragment
    ):
        raise ValueError("Provider source must use its pinned PyPI HTTPS artifact URL")
    connection = http.client.HTTPSConnection("files.pythonhosted.org", timeout=60)
    try:
        connection.request("GET", parts.path, headers={"User-Agent": "AI-Skills-Provider-Setup/1"})
        response = connection.getresponse()
        raw = response.read(pin["archive_bytes"] + 1)
        status = response.status
    finally:
        connection.close()
    metadata = {
        "url": pin["archive_url"],
        "status_code": status,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    (home / "upstream-response.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8", newline="\n")
    archive = home / "upstream.tar.gz"
    archive.write_bytes(raw)
    if status != 200:
        raise ValueError("Pinned source download failed; redirects and alternate sources are not accepted")
    if len(raw) != pin["archive_bytes"] or metadata["sha256"] != pin["archive_sha256"]:
        raise ValueError("Downloaded source differs from the pinned archive")
    return archive
