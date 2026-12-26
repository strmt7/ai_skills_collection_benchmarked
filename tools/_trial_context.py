"""Construct private Codex trial contexts without importing host agent state."""

from __future__ import annotations

import ctypes
import json
import os
import sys
import tempfile
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from time import sleep
from uuid import UUID

from _trial_catalog import LocalCatalog, NativeCatalog
from _trial_provider import provider_options, validate_provider
from _trial_signin import NativeSignin, home_identity
from _windows_appcontainer import checked_path

DISABLED_FEATURES = (
    "daemon_auto_start",
    "memories",
    "plugins",
    "apps",
    "multi_agent",
    "browser_use",
    "computer_use",
    "skill_search",
    "skill_mcp_dependency_install",
)
SYSTEM_VARIABLES = ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "SYSTEMDRIVE")
CLEANUP_RETRY_DELAYS = (0.05, 0.1, 0.2, 0.4, 0.8)
# The pinned native shell passed the full command control at this profile length.
WINDOWS_NATIVE_PROFILE_LIMIT = 228  # UTF-16 code units, including the terminating NUL.
WINDOWS_KNOWN_FOLDER_DEFAULT_PATH = 0x00000400
TRIAL_PATH_HINT = "Set TEMP and TMP for the controller to a short, writable local path."
TOOL_PROFILE_DIRECTORY = ".trial-profile"
MODULE_CACHE_FILE = Path("profile/AppData/Local/ModuleAnalysisCache")


class TrialPathAdmissionError(ValueError):
    """No owned launch paths meet the native shell's requirements."""


def _windows_local_app_data() -> Path:
    """Resolve default Local AppData outside the controller's redirected profile."""
    return _windows_known_folder("F1B32785-6FBA-4FCF-9D55-7B8E7F157091", WINDOWS_KNOWN_FOLDER_DEFAULT_PATH)


def windows_user_profile() -> Path:
    """Resolve the current user's FOLDERID_Profile independently of trial environment overrides."""
    return _windows_known_folder("5E6C858F-0E22-4760-9AFE-EA3317B67173", 0)


def _windows_known_folder(folder_id: str, flags: int) -> Path:
    if sys.platform != "win32":
        raise OSError("Known folder resolution requires Windows")
    identifier = (ctypes.c_ubyte * 16).from_buffer_copy(UUID(folder_id).bytes_le)
    get_folder = ctypes.WinDLL("shell32").SHGetKnownFolderPath
    get_folder.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]
    get_folder.restype = ctypes.c_long
    free = ctypes.WinDLL("ole32").CoTaskMemFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = None
    folder = ctypes.c_wchar_p()
    try:
        result = get_folder(ctypes.byref(identifier), flags, None, ctypes.byref(folder))
        if result:
            raise OSError(f"SHGetKnownFolderPath failed for {folder_id} (HRESULT 0x{result & 0xFFFFFFFF:08x})")
        value = folder.value
        if not value or not Path(value).is_absolute():
            raise ValueError("Windows returned an invalid known folder path")
        return Path(value)
    finally:
        if folder:
            free(folder)


def _require_native_profile_paths(*homes: Path) -> None:
    if sys.platform == "win32":
        for home in homes:
            units = len(str(home / MODULE_CACHE_FILE).encode("utf-16-le", errors="surrogatepass")) // 2
            if units + 1 > WINDOWS_NATIVE_PROFILE_LIMIT:
                raise TrialPathAdmissionError(
                    f"Native shell profile needs {units + 1} UTF-16 code units and the qualified limit is "
                    f"{WINDOWS_NATIVE_PROFILE_LIMIT}"
                )


def _cleanup_trial_directory(directory: tempfile.TemporaryDirectory[str]) -> None:
    for delay in CLEANUP_RETRY_DELAYS:
        try:
            directory.cleanup()
        except PermissionError as error:
            if getattr(error, "winerror", None) != 32:
                raise
            sleep(delay)
        else:
            break
    else:
        directory.cleanup()

    # A missing target behind a dangling link does not prove the entry is gone.
    try:
        Path(directory.name).lstat()
    except FileNotFoundError:
        return
    raise OSError("Trial directory still present after cleanup")


@contextmanager
def temporary_trial_paths() -> Iterator[tuple[Path, Path]]:
    """Reserve separate subject and controller paths that the native shell can use."""
    locations: list[tuple[str, Callable[[], str | Path]]] = [("system temporary directory", tempfile.gettempdir)]
    if sys.platform == "win32":
        locations.append(("Windows Local AppData", _windows_local_app_data))
    failures: list[str] = []
    preferred_error: OSError | None = None
    for label, locate in locations:
        try:
            directory = tempfile.TemporaryDirectory(prefix="skills-trial-", dir=checked_path(Path(locate())))
        except (OSError, ValueError) as error:
            if not failures and isinstance(error, OSError):
                preferred_error = error
            failures.append(f"{label} ({error})")
            continue
        try:
            try:
                # Codex renders the native spelling of the existing directory in prompts.
                # Admit the original path before resolution, then check the resolved spelling too.
                original = checked_path(Path(directory.name))
                identity = original.stat()
                root = checked_path(original.resolve(strict=True))
                if not os.path.samestat(identity, root.stat()):
                    raise ValueError("The temporary trial directory changed during resolution")
                workspace, controller = root / "workspace", root / "controller"
                _require_native_profile_paths(controller, workspace / TOOL_PROFILE_DIRECTORY)
            except (OSError, ValueError) as error:
                failures.append(f"{label} ({error})")
                continue
            yield workspace, controller
            return
        finally:
            _cleanup_trial_directory(directory)
    if preferred_error is not None:
        raise preferred_error
    raise TrialPathAdmissionError(f"Cannot reserve native trial paths. {TRIAL_PATH_HINT} " + ". ".join(failures))


@dataclass(frozen=True)
class TrialContext:
    """Controller state stays outside the writable subject workspace."""

    home: Path
    workspace: Path
    cli: Path
    python: Path
    readable_roots: tuple[Path, ...]
    controller_environment: dict[str, str] = field(repr=False)
    tool_environment: dict[str, str]
    signin: NativeSignin | None = field(default=None, repr=False)
    native_catalog: NativeCatalog | None = field(default=None, repr=False)
    local_catalog: LocalCatalog | None = field(default=None, repr=False)


def profile_directories(home: Path) -> dict[str, str]:
    """Create only the declared private profile directories."""
    environment = {}
    for key, relative in {
        "HOME": "profile",
        "USERPROFILE": "profile",
        "APPDATA": "profile/AppData/Roaming",
        "LOCALAPPDATA": "profile/AppData/Local",
        "TEMP": "temporary",
        "TMP": "temporary",
    }.items():
        path = home / relative
        path.mkdir(parents=True, exist_ok=True)
        environment[key] = str(path)
    environment["PSModuleAnalysisCachePath"] = str(home / MODULE_CACHE_FILE)
    return environment


def create_context(
    home: Path,
    workspace: Path,
    cli: Path,
    python: Path,
    readable_roots: tuple[Path, ...],
    *,
    parent: Mapping[str, str] | None = None,
) -> TrialContext:
    """Create a new empty controller home and a separate shell profile."""
    home, workspace, cli, python = (checked_path(path) for path in (home, workspace, cli, python))
    roots = tuple(dict.fromkeys(checked_path(path) for path in readable_roots))
    if home.exists() or not workspace.is_dir() or not cli.is_file() or not python.is_file() or not roots:
        raise ValueError("A fresh controller home, existing workspace, CLI and runtime roots are required")
    if home.is_relative_to(workspace) or workspace.is_relative_to(home):
        raise ValueError("Controller home and subject workspace must not overlap")
    for root in roots:
        if (
            not root.is_dir()
            or root == Path(root.anchor)
            or home.is_relative_to(root)
            or root.is_relative_to(home)
            or workspace.is_relative_to(root)
            or root.is_relative_to(workspace)
        ):
            raise ValueError("Runtime read grants must be disjoint from controller and subject state")
    if any(not any(executable.is_relative_to(root) for root in roots) for executable in (cli, python)):
        raise ValueError("Explicit read grants must cover the CLI and Python runtime")
    tool_home = checked_path(workspace / TOOL_PROFILE_DIRECTORY)
    if tool_home.exists():
        raise ValueError("The subject profile path is reserved for the runner")
    _require_native_profile_paths(home, tool_home)
    inherited = {key.upper(): value for key, value in (os.environ if parent is None else parent).items()}
    if any(not inherited.get(key) for key in SYSTEM_VARIABLES):
        raise ValueError("The native Windows system environment is incomplete")
    core = {key: inherited[key] for key in SYSTEM_VARIABLES}
    system = Path(core["SYSTEMROOT"])
    core["PATH"] = os.pathsep.join(
        str(path)
        for path in (
            python.parent,
            cli.parent,
            *(root / "codex-path" for root in roots if (root / "codex-path").is_dir()),
            system / "System32",
            system / "System32/WindowsPowerShell/v1.0",
        )
    )
    home.mkdir(parents=True, exist_ok=False)
    controller = {**core, **profile_directories(home), "CODEX_HOME": str(home / "profile")}
    tools = {**core, **profile_directories(tool_home), "PYTHONNOUSERSITE": "1", "PYTHONUTF8": "1"}
    return TrialContext(home, workspace, cli, python, roots, controller, tools)


def inline_table(values: Mapping[str, str | Mapping[str, str]]) -> str:
    """Encode Windows paths as quoted TOML keys and values."""
    return (
        "{"
        + ",".join(
            json.dumps(key) + "=" + (inline_table(value) if isinstance(value, Mapping) else json.dumps(value))
            for key, value in sorted(values.items())
        )
        + "}"
    )


def options(
    context: TrialContext,
    model: str,
    reasoning_effort: str,
    *,
    protected_profile: Path | None = None,
    for_exec: bool = False,
) -> list[str]:
    """Use the same context and permission settings in probes and model trials."""
    if not model or "\0" in model or reasoning_effort not in {"low", "medium", "high", "xhigh", "max"}:
        raise ValueError("An explicit model and supported reasoning effort are required")
    filesystem: dict[str, str | Mapping[str, str]] = {
        ":minimal": "read",
        **{str(path): "read" for path in context.readable_roots},
        ":workspace_roots": {".": "write", ".git": "read", ".agents": "read", ".codex": "read", ".aws": "read"},
    }
    if context.signin is not None:
        filesystem[str(context.signin.home)] = "deny"
    if protected_profile is not None:
        filesystem[str(protected_profile)] = "deny"
    settings = {
        "model": json.dumps(model),
        "approval_policy": '"never"',
        "default_permissions": '"trial"',
        "windows.sandbox": '"mxc"',
        "permissions.trial.filesystem": inline_table(filesystem),
        "permissions.trial.network.enabled": "false",
        "shell_environment_policy.inherit": '"none"',
        "shell_environment_policy.set": inline_table(context.tool_environment),
        "project_doc_max_bytes": "0",
        "skills.include_instructions": "false",
        "skills.bundled.enabled": "false",
        "tools.experimental_request_user_input.enabled": "false",
        "features.skip_host_skill_discovery": "true",
        "features.multi_agent_v2.enabled": "false",
        "features.multi_agent_v2.disable_native_tools": "true",
        **{f"features.{name}": "false" for name in DISABLED_FEATURES},
    }
    if not for_exec:
        # App-server takes configuration values. Exec has dedicated flags for these.
        settings["model_reasoning_effort"] = json.dumps(reasoning_effort)
        settings["web_search"] = '"disabled"'
    return [argument for key, value in settings.items() for argument in ("-c", f"{key}={value}")]


def command(
    context: TrialContext, model: str, reasoning_effort: str, *, provider: dict[str, str] | None = None
) -> list[str]:
    if provider is not None and validate_provider(provider).get("authentication") == "codex_signin":
        if (
            context.signin is None
            or home_identity(str(context.signin.home)) != home_identity(provider["codex_home"])
            or context.signin.store != provider["credential_store"]
            or context.controller_environment.get("CODEX_HOME") != str(context.signin.home)
            or context.native_catalog is None
            or context.local_catalog is not None
        ):
            raise ValueError("The native sign-in declaration lacks its active admitted controller binding")
    elif context.signin is not None or context.native_catalog is not None:
        raise ValueError("A native sign-in binding requires its explicit provider declaration")
    if context.local_catalog is not None and (
        provider is None
        or validate_provider(provider).get("authentication") != "none"
        or context.local_catalog.metadata()["slug"] != model
    ):
        raise ValueError("Local model catalog differs from the anonymous provider or requested model")
    return [
        str(context.cli),
        *options(context, model, reasoning_effort, for_exec=True),
        *(provider_options(provider) if provider is not None else []),
        *(
            ["-c", "model_catalog_json=" + json.dumps(str(context.native_catalog.path(context.cli)))]
            if context.native_catalog is not None
            else []
        ),
        *(
            ["-c", "model_catalog_json=" + json.dumps(str(context.local_catalog.path()))]
            if context.local_catalog is not None
            else []
        ),
        "exec",
        "--web-search",
        "disabled",
        "--effort",
        reasoning_effort,
        "--ephemeral",
        "--ignore-user-config",
        "--skip-git-repo-check",
        "--json",
        "-C",
        str(context.workspace),
        "-",
    ]
