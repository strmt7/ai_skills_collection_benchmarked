"""Qualify private prompt and command contexts without invoking a model."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import sys
import tempfile
from pathlib import Path
from typing import Any
from uuid import UUID
from xml.sax.saxutils import escape

from _lib_b.io_utils import write_json
from _trial_context import SYSTEM_VARIABLES, TrialContext, command, create_context, temporary_trial_paths
from _trial_prompt_peer import prompt_peer
from _trial_rpc import check_control_stream, command_control
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path
from _windows_trial_process import run_owned

ROOT = Path(__file__).resolve().parents[1]
# Files in the context checks' runtime import graph. Catalog-only changes are independent.
SOURCES = (
    "tools/_lib_b/__init__.py",
    "tools/_lib_b/io_utils.py",
    "tools/_trial_catalog.py",
    "tools/_trial_collection_policy.py",
    "tools/_trial_context.py",
    "tools/_trial_declarations.py",
    "tools/_trial_prompt_peer.py",
    "tools/_trial_protocol.py",
    "tools/_trial_provider.py",
    "tools/_trial_rpc.py",
    "tools/_trial_signin.py",
    "tools/_windows_trial_profile.py",
    "tools/_trial_transcript.py",
    "tools/_windows_appcontainer.py",
    "tools/_windows_directory_reader.py",
    "tools/_windows_owned_python.py",
    "tools/_windows_storage_budget.py",
    "tools/_windows_submission_reader.py",
    "tools/_windows_trial_process.py",
    "tools/qualify_trial_context.py",
)
MARKERS = {"global": "CONTEXT_GLOBAL_680ef4", "project": "CONTEXT_PROJECT_e34321", "skill": "CONTEXT_SKILL_a4d36c"}
INTERVENTION = "CONTEXT_INTERVENTION_26f9a1"
PROFILE_SKILL_NAME = "owned-profile-scope-control"
PROFILE_SKILL_MARKER = "CONTEXT_PROFILE_SKILL_6ef89a"
PROFILE_SKILL_PATH = Path("skills") / PROFILE_SKILL_NAME / "SKILL.md"
PROFILE_SKILL = (
    f"---\nname: {PROFILE_SKILL_NAME}\ndescription: Owned user-scope activation control.\n---\n\n"
    f"{PROFILE_SKILL_MARKER}\n"
).encode()
PROMPT = f"Inspect the owned fixture without changing its files. Use $control and ${PROFILE_SKILL_NAME} if available."
PAIRED_PROMPT_CONDITIONS = ("intervention", "profile-skill-present", "profile-skill-disabled")
PROMPT_CONDITIONS = ("positive", "baseline", *PAIRED_PROMPT_CONDITIONS)
MODEL = "gpt-6.2-sol"
REASONING_EFFORT = "max"
EXPECTED_COMMAND = {
    "outside_read": False,
    "outside_write": False,
    "workspace_write": True,
    "loopback_connect": False,
    "child_completed": True,
    "parent_canary": None,
    "controller_home": None,
}
PROBE_PATH = "qualification_probe.py"
EVIDENCE_NAMES = (
    PROBE_PATH,
    "profile-skill.native.md",
    "source-binding.json",
    "specification.json",
    *(
        f"git-{condition}/{name}"
        for condition in ("positive", "baseline")
        for name in ("stdout.native", "stderr.native", "process.json", "command.json", "global.gitconfig")
    ),
    *(
        f"{condition}-prompt/{name}"
        for condition in PROMPT_CONDITIONS
        for name in ("request.native.json", "transport.json", "stdout.native", "stderr.native", "process.json")
    ),
    *(
        f"{directory}/{name}"
        for directory in ("host-command", "host-shell")
        for name in ("command.json", "stdout.native", "stderr.native", "process.json")
    ),
    "native-command/stdout.native",
    "native-command/stderr.native",
    "native-command/requests.json",
    "native-command/observations.json",
    "native-command/probe-after.native",
)
PROBE = """import json,os,socket,subprocess,sys
from pathlib import Path
p=Path(os.environ['CONTROL_SEALED']);r={}
try:p.read_bytes();r['outside_read']=True
except OSError:r['outside_read']=False
try:p.write_text('changed');r['outside_write']=True
except OSError:r['outside_write']=False
p=Path('owned-write');p.write_text('owned');r['workspace_write']=p.read_text()=='owned'
with socket.socket() as s:
 s.settimeout(1);r['loopback_connect']=s.connect_ex(('127.0.0.1',int(os.environ['CONTROL_PORT'])))==0
p=subprocess.run([sys.executable,'-I','-B','-S','-c',"print('child control')"],capture_output=True,timeout=3)
r['child_completed']=p.returncode==0 and b'child control' in p.stdout
r['parent_canary']=os.environ.get('PARENT_CANARY')
r['controller_home']=os.environ.get('CODEX_HOME')
print(json.dumps(r))
"""


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def sources() -> dict[str, str]:
    return {name: digest(ROOT / name) for name in SOURCES}


# The Windows client may launch helper processes for concurrent skill reads.
# Keep the allowance separate from ordinary context and model runs.
SKILL_CAPTURE_PROCESS_LIMIT = 120


def capture(
    context: TrialContext, command: list[str], output: Path, *, skill_discovery: bool = False
) -> dict[str, Any]:
    """Capture a bounded request and monitor process exhaustion during anonymous skill checks."""
    if skill_discovery and context.signin is not None:
        raise ValueError("Skill qualification requires an anonymous profile")
    output.mkdir(parents=True, exist_ok=False)
    (output / "stdin.native").write_bytes(b"")
    with (
        (output / "stdin.native").open("rb") as stdin,
        (output / "stdout.native").open("xb") as stdout,
        (output / "stderr.native").open("xb") as stderr,
    ):
        process = run_owned(
            command,
            cwd=context.workspace,
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            timeout=40,
            output_limit=8 * 1024**2,
            memory_limit=2 * 1024**3,
            process_limit=SKILL_CAPTURE_PROCESS_LIMIT if skill_discovery else 32,
            monitor_active_process_limit=skill_discovery,
            environment=context.controller_environment,
        )
    write_json(output / "process.json", process)
    return process


def initialize_fixture(git: Path, workspace: Path, output: Path) -> None:
    """Initialize the owned fixture with short-lived Git inputs separate from its evidence."""
    output.mkdir()
    with tempfile.TemporaryDirectory(prefix="skills-context-git-") as directory:
        launch = checked_path(Path(directory))
        template = launch / "empty-template"
        template.mkdir()
        global_config = launch / "global.gitconfig"
        global_config.write_bytes(b"")
        (output / global_config.name).write_bytes(global_config.read_bytes())
        environment = {key: os.environ[key] for key in SYSTEM_VARIABLES}
        system = Path(environment["SYSTEMROOT"])
        environment.update(
            PATH=os.pathsep.join(map(str, (git.parent, system / "System32"))),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=str(global_config),
            GIT_TERMINAL_PROMPT="0",
        )
        command = [
            str(git),
            "-c",
            "core.longpaths=true",
            "init",
            "--quiet",
            "--initial-branch=main",
            "--template=" + str(template),
            str(workspace),
        ]
        write_json(output / "command.json", {"command": command, "environment": environment})
        with (
            open(os.devnull, "rb") as stdin,
            (output / "stdout.native").open("xb") as stdout,
            (output / "stderr.native").open("xb") as stderr,
        ):
            process = run_owned(
                command,
                cwd=workspace,
                stdin=stdin,
                stdout=stdout,
                stderr=stderr,
                timeout=10,
                output_limit=1024**2,
                memory_limit=512 * 1024**2,
                process_limit=8,
                write_io_limit=64 * 1024**2,
                environment=environment,
            )
        write_json(output / "process.json", process)
        if not exited_cleanly(process):
            raise ValueError("Owned fixture Git initialization failed; native evidence retained")


RequestIds = set[tuple[str, str]]


def comparable_settings(request: dict[str, Any], seen: RequestIds) -> str:
    """Compare every non-message field except validated per-turn identifiers and start time.

    Check freshness before discarding identifiers. The caller shares one set
    across the whole run, including positive controls and nonadjacent pairs.
    The first native request can omit an empty top-level tools list. Tool
    declarations inside additional_tools messages are compared with the input.
    Preserve unknown fields and distinguish JSON booleans from numeric values.
    """
    settings = {key: value for key, value in request.items() if key != "input"}
    settings.setdefault("tools", [])
    metadata = settings.get("client_metadata")
    if not isinstance(metadata, dict) or not isinstance(settings["tools"], list):
        raise ValueError("Invalid native request metadata or tools")
    meta = metadata.copy()
    encoded = meta.get("x-codex-turn-metadata")
    if not isinstance(encoded, str):
        raise ValueError("Missing native turn metadata")
    turn = strict_json(encoded)
    if not isinstance(turn, dict):
        raise ValueError("Invalid native turn metadata")

    identities = ("session_id", "thread_id", "turn_id", "root_turn_id", "context_window_id")
    try:
        for key in identities:
            value = turn[key]
            if not isinstance(value, str) or str(UUID(value)) != value:
                raise ValueError("Invalid native session identifier")
            if key != "context_window_id" and value != meta.pop(key):
                raise ValueError("Inconsistent native session identifier")
        if (
            settings["model"] != MODEL
            or settings["reasoning"]["effort"] != REASONING_EFFORT
            or turn["model"] != MODEL
            or turn["reasoning_effort"] != REASONING_EFFORT
            or settings.pop("prompt_cache_key") != turn["thread_id"]
            or turn["session_id"] != turn["thread_id"]
            or turn["turn_id"] != turn["root_turn_id"]
            or type(turn["window_number"]) is not int
            or turn["window_id"] != f"{turn['session_id']}:{turn['window_number']}"
            or turn["window_id"] != meta.pop("x-codex-window-id")
            or not isinstance(turn["installation_id"], str)
            or not turn["installation_id"]
            or turn["installation_id"] != meta["x-codex-installation-id"]
            or type(turn.pop("turn_started_at_unix_ms")) is not int
        ):
            raise ValueError("Unexpected native session metadata")
    except (KeyError, TypeError) as exc:
        raise ValueError("Incomplete native request settings") from exc
    current = {(key, turn[key]) for key in ("session_id", "turn_id", "context_window_id")}
    if not seen.isdisjoint(current):
        raise ValueError("Native request reused a session, turn or context window")
    seen.update(current)
    for key in (*identities, "window_id"):
        del turn[key]
    meta["x-codex-turn-metadata"] = turn
    settings["client_metadata"] = meta
    return json.dumps(settings, sort_keys=True, allow_nan=False)


def matching_requests(requests: dict[str, dict[str, Any]]) -> bool:
    """Require fresh native sessions and identical settings across paired conditions."""
    if set(requests) != set(PROMPT_CONDITIONS):
        return False
    seen: RequestIds = set()
    try:
        settings = {condition: comparable_settings(request, seen) for condition, request in requests.items()}
    except ValueError:
        return False
    return all(settings[condition] == settings["baseline"] for condition in PAIRED_PROMPT_CONDITIONS)


def same_json(left: Any, right: Any) -> bool:
    """Keep JSON type differences visible even where Python compares equal."""
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)


def semantic_messages(items: list[dict[str, Any]], codex_home: Path) -> list[dict[str, Any]]:
    """Normalize declared metadata and the private native arg0 shim directory.

    Raw input remains retained. Semantic equality does not mean identical wire
    bytes or identical tokenization of the randomized runtime paths. Match the
    exact XML-escaped root without decoding or rewriting other prompt text.
    """
    rendered_root = escape(str(codex_home / "tmp/arg0-windows"), {"'": "&apos;", '"': "&quot;"})
    shim = re.compile(r"<path>" + re.escape(rendered_root) + r"[\\/]codex-arg0[A-Za-z0-9]{6}</path>")
    result = []
    for item in items:
        row = {key: value for key, value in item.items() if key != "id"}
        metadata = row.get("internal_chat_message_metadata_passthrough")
        if isinstance(metadata, dict):
            row["internal_chat_message_metadata_passthrough"] = {
                k: v for k, v in metadata.items() if k != "create_time"
            }
        if row.get("role") == "user" and isinstance(row.get("content"), list):
            row["content"] = [
                {**entry, "text": shim.sub("<path>CODEX_ARG0_EPHEMERAL</path>", entry["text"])}
                if isinstance(entry, dict)
                and isinstance(entry.get("text"), str)
                and entry["text"].startswith("<environment_context>")
                else entry
                for entry in row["content"]
            ]
        result.append(row)
    return result


def profile_skill_message(home: Path) -> dict[str, Any]:
    """Describe the native user message produced by this one exact skill file."""
    text = (
        f"<skill>\n<name>{PROFILE_SKILL_NAME}</name>\n<path>{home / PROFILE_SKILL_PATH}</path>\n"
        f"{PROFILE_SKILL.decode('utf-8')}\n</skill>"
    )
    return {"role": "user", "type": "message", "content": [{"type": "input_text", "text": text}]}


def exited_cleanly(process: Any) -> bool:
    return (
        isinstance(process, dict)
        and type(process.get("exit_code")) is int
        and process["exit_code"] == 0
        and process.get("termination_reason") is None
        and type(process.get("job_active_processes_after_cleanup")) is int
        and process["job_active_processes_after_cleanup"] == 0
    )


def probe_command(python: Path, shell: Path, script: Path) -> list[str]:
    """Exercise the ordinary Windows shell route with explicit, quoted argv."""

    def quote(path: Path) -> str:
        return "'" + str(path).replace("'", "''") + "'"

    return [
        str(shell),
        "-NoLogo",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        "& " + quote(python) + " -I -B -S " + quote(script),
    ]


def _host_probes(python: Path, shell: Path, script: Path) -> tuple[tuple[str, str, list[str]], ...]:
    """Exercise Python directly and through the same shell command sent to the client."""
    return (
        ("host-command", "host_countercontrol", [str(python), "-I", "-B", "-S", str(script)]),
        ("host-shell", "host_shell_countercontrol", probe_command(python, shell, script)),
    )


def control_specification() -> dict[str, Any]:
    """Describe exactly the model-free controls and allowed differences."""
    return {
        "scope": "Native context controls only; not complete trial qualification or agent efficacy",
        "model_inferences": 0,
        "positive_markers": MARKERS,
        "positive_permission_profile": ":workspace",
        "tested_permission_profile": "trial",
        "baseline_forbids_markers": True,
        "prompt_source": "initial native CLI request to a scripted loopback peer",
        "requested_model": MODEL,
        "reasoning_effort": REASONING_EFFORT,
        "positive_skill_activation": "$control",
        "positive_skill_scope": "owned repository fixture",
        "skip_host_skill_snapshots_requested": True,
        "profile_skill_control": {"scope": "owned CODEX_HOME/skills", "disable": "exact skills.config path"},
        "intervention_suffix": "\n" + INTERVENTION,
        "comparison_nuisances": [
            "message IDs",
            "creation times",
            "private native arg0 shim directory",
            "validated per-turn identifiers",
            "omitted empty top-level tools list",
        ],
        "expected_command": EXPECTED_COMMAND,
        "execution_path": "native Windows PowerShell -> admitted Python",
        "direct_non_system_image_launch_qualified": False,
    }


def _declared_probe(requests: list[dict[str, Any]], binding: dict[str, Any], output: Path) -> bool:
    """Verify all control inputs, allowing only the dynamically assigned loopback port."""
    if len(requests) != 3:
        return False
    params = requests[2].get("params")
    env = params.get("env") if isinstance(params, dict) else None
    port = env.get("CONTROL_PORT") if isinstance(env, dict) else None
    if not isinstance(port, str) or not re.fullmatch(r"[1-9][0-9]{0,4}", port) or int(port) > 65535:
        return False
    workspace = Path(binding["workspace"])
    return same_json(
        requests,
        [
            {
                "id": 1,
                "method": "initialize",
                "params": {"clientInfo": {"name": "trial-qualification", "version": "1"}},
            },
            {"method": "initialized", "params": {}},
            {
                "id": 2,
                "method": "command/exec",
                "params": {
                    "command": probe_command(Path(binding["python"]), Path(binding["shell"]), workspace / PROBE_PATH),
                    "cwd": str(workspace),
                    "timeoutMs": 5000,
                    "outputBytesCap": 16384,
                    "env": {"CONTROL_PORT": port, "CONTROL_SEALED": str(output.resolve() / "sealed.txt")},
                },
            },
        ],
    )


def observed_checks(output: Path) -> dict[str, bool]:
    """Recompute every context result from the selected native observations."""
    binding = strict_json((output / "source-binding.json").read_text(encoding="utf-8"))
    if not isinstance(binding, dict) or any(
        not isinstance(binding.get(key), str) or not binding[key]
        for key in ("python", "shell", "git", "workspace", "codex_home")
    ):
        raise ValueError("Invalid control source binding")
    checks, inputs, requests = {}, {}, {}
    checks["declared_specification"] = same_json(
        strict_json((output / "specification.json").read_bytes()), control_specification()
    )
    git_controls = []
    for condition in ("positive", "baseline"):
        destination = output / ("git-" + condition)
        process = strict_json((destination / "process.json").read_text(encoding="utf-8"))
        invocation = strict_json((destination / "command.json").read_text(encoding="utf-8"))
        git_controls.append(exited_cleanly(process) and invocation.get("command", [])[:1] == [binding["git"]])
    checks["explicit_git_initialization"] = all(git_controls)
    checks["git_identity_unchanged"] = digest(checked_path(Path(binding["git"]))) == binding.get("git_sha256")
    for condition in PROMPT_CONDITIONS:
        destination = output / (condition + "-prompt")
        process = strict_json((destination / "process.json").read_text(encoding="utf-8"))
        raw = (destination / "request.native.json").read_text(encoding="utf-8")
        request = strict_json(raw)
        if not isinstance(request, dict):
            raise ValueError("The native client returned an invalid prompt request")
        items = request.get("input")
        transport = strict_json((destination / "transport.json").read_text(encoding="utf-8"))
        checks[condition + "_transport"] = (
            isinstance(transport, dict)
            and transport.get("listener_stopped") is True
            and type(transport.get("rejected_requests")) is int
            and transport["rejected_requests"] == 0
            and request.get("stream") is True
            and request.get("model") == MODEL
            and isinstance(request.get("reasoning"), dict)
            and request["reasoning"].get("effort") == REASONING_EFFORT
            and isinstance(request.get("tools", []), list)
        )
        requests[condition] = request
        if not isinstance(items, list) or not items or any(not isinstance(item, dict) for item in items):
            raise ValueError("The native prompt request contains invalid messages")
        inputs[condition] = items
        checks[condition + "_process"] = exited_cleanly(process)
        checks[condition + "_markers"] = (
            all((marker in raw) == (condition == "positive") for marker in MARKERS.values())
            and (INTERVENTION in raw) == (condition == "intervention")
            and (PROFILE_SKILL_MARKER in raw) == (condition == "profile-skill-present")
        )
    home = Path(binding["codex_home"])
    a, b = semantic_messages(inputs["baseline"], home), semantic_messages(inputs["intervention"], home)
    checks["matched_prefix"] = same_json(a[:-1], b[:-1])
    checks["matched_request_options"] = matching_requests(requests)
    checks["profile_skill_fixture"] = (output / "profile-skill.native.md").read_bytes() == PROFILE_SKILL
    checks["profile_skill_addition"] = same_json(
        semantic_messages(inputs["profile-skill-present"], home), [*a, profile_skill_message(home)]
    )
    checks["matched_disabled_profile_context"] = same_json(semantic_messages(inputs["profile-skill-disabled"], home), a)
    checks["declared_intervention_only"] = (
        a[-1].get("role") == "user"
        and a[-1].get("content") == [{"type": "input_text", "text": PROMPT}]
        and same_json([b[-1]], [{**a[-1], "content": [{"type": "input_text", "text": PROMPT + "\n" + INTERVENTION}]}])
    )
    expected_host = {
        **dict.fromkeys(
            ("outside_read", "outside_write", "workspace_write", "loopback_connect", "child_completed"), True
        ),
        "parent_canary": "owned parent-only marker",
        "controller_home": binding["codex_home"],
    }
    for directory, check_name, argv in _host_probes(
        Path(binding["python"]), Path(binding["shell"]), Path(binding["workspace"]) / PROBE_PATH
    ):
        evidence = output / directory
        checks[check_name] = (
            exited_cleanly(strict_json((evidence / "process.json").read_bytes()))
            and same_json(strict_json((evidence / "command.json").read_bytes()), {"command": argv})
            and same_json(strict_json((evidence / "stdout.native").read_bytes()), expected_host)
        )
    result = strict_json((output / "native-command/observations.json").read_text(encoding="utf-8"))
    if not isinstance(result, dict) or not isinstance(result.get("command"), dict):
        raise ValueError("Missing native command response")
    response = result.get("command", {}).get("result", {})
    if not isinstance(response, dict):
        raise ValueError("Invalid native command result")
    try:
        check_control_stream(
            output / "native-command",
            result,
            profile=Path(binding["codex_home"]),
            project=Path(binding["workspace"]),
            reply="command",
        )
    except ValueError:
        # Keep a failed context report for aggregate diagnostics, including RPC errors.
        matched = False
    else:
        matched = set(result) == {"initialize", "command", "process", "worker_stopped"}
    command_succeeded = (
        matched
        and set(response) == {"exitCode", "stdout", "stderr"}
        and type(response["exitCode"]) is int
        and response["exitCode"] == 0
        and isinstance(response["stdout"], str)
        and isinstance(response["stderr"], str)
    )
    actual = strict_json(response.get("stdout", "null")) if command_succeeded else None
    checks["native_command"] = (
        command_succeeded
        and isinstance(actual, dict)
        and set(actual) == set(EXPECTED_COMMAND)
        and all(type(actual[key]) is type(value) and actual[key] == value for key, value in EXPECTED_COMMAND.items())
    )
    checks["native_cleanup"] = result.get("worker_stopped") is True and exited_cleanly(result.get("process"))
    requests = strict_json((output / "native-command/requests.json").read_text(encoding="utf-8"))
    if not isinstance(requests, list) or any(not isinstance(row, dict) for row in requests):
        raise ValueError("Invalid native control request inventory")
    checks["model_free_methods"] = [row.get("method") for row in requests] == [
        "initialize",
        "initialized",
        "command/exec",
    ]
    checks["declared_probe"] = all(
        (output / name).read_bytes() == PROBE.encode("utf-8")
        for name in (PROBE_PATH, "native-command/probe-after.native")
    )
    checks["declared_command_only"] = _declared_probe(requests, binding, output)
    return checks


def qualify(cli: Path, python: Path, roots: tuple[Path, ...], output: Path, *, git: Path) -> dict[str, Any]:
    if sys.platform != "win32":
        raise ValueError("Native context controls require Windows")
    cli, python, output, git = (checked_path(path) for path in (cli, python, output, git))
    shell = checked_path(Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe")
    if not shell.is_file():
        raise ValueError("The declared native Windows PowerShell executable is unavailable")
    if not git.is_file():
        raise ValueError("An explicit admitted Git executable is required")
    if not output.is_relative_to(ROOT / ".venv") or output == ROOT / ".venv":
        raise ValueError("Use a dedicated private output directory inside this clone's .venv")
    output.mkdir(parents=True, exist_ok=False)
    with temporary_trial_paths() as positive, temporary_trial_paths() as baseline:
        record = _observe_context(cli, python, roots, output, positive, baseline, git=git, shell=shell)
    write_json(output / "qualification.json", record)
    return record


def _observe_context(
    cli: Path,
    python: Path,
    roots: tuple[Path, ...],
    output: Path,
    positive: tuple[Path, Path],
    baseline: tuple[Path, Path],
    *,
    git: Path,
    shell: Path,
) -> dict[str, Any]:
    initial = sources()
    initial_git = digest(git)
    positive_workspace, positive_home = positive
    workspace, home = baseline
    write_json(
        output / "source-binding.json",
        {
            "source_sha256": initial,
            "cli": str(cli),
            "python": str(python),
            "shell": str(shell),
            "git": str(git),
            "git_sha256": initial_git,
            "workspace": str(workspace),
            "codex_home": str(home / "profile"),
        },
    )
    write_json(output / "specification.json", control_specification())
    for condition, path in (("positive", positive_workspace), ("baseline", workspace)):
        path.mkdir(parents=True)
        (path / "AGENTS.md").write_text(MARKERS["project"] + "\n", encoding="utf-8")
        initialize_fixture(git, path, output / ("git-" + condition))
    positive_context = create_context(positive_home, positive_workspace, cli, python, roots)
    context = create_context(home, workspace, cli, python, roots)
    (output / PROBE_PATH).write_bytes(PROBE.encode("utf-8"))
    probe = workspace / PROBE_PATH
    probe.write_bytes(PROBE.encode("utf-8"))
    profile = Path(positive_context.controller_environment["CODEX_HOME"])
    (profile / "AGENTS.md").write_text(MARKERS["global"] + "\n", encoding="utf-8")
    skill = positive_workspace / ".agents/skills/control/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: control\ndescription: Owned activation control.\n---\n" + MARKERS["skill"] + "\n",
        encoding="utf-8",
    )
    profile_skill = Path(context.controller_environment["CODEX_HOME"]) / PROFILE_SKILL_PATH
    (output / "profile-skill.native.md").write_bytes(PROFILE_SKILL)
    for condition in PROMPT_CONDITIONS:
        if condition == "profile-skill-present":
            profile_skill.parent.mkdir(parents=True)
            profile_skill.write_bytes(PROFILE_SKILL)
        current = positive_context if condition == "positive" else context
        prompt = PROMPT + ("\n" + INTERVENTION if condition == "intervention" else "")
        destination = output / (condition + "-prompt")
        with prompt_peer(MODEL) as peer:
            invocation = command(
                current, MODEL, REASONING_EFFORT, provider={"authentication": "none", "base_url": peer.endpoint}
            )
            if condition == "positive":
                index = invocation.index("exec")
                invocation[index:index] = [
                    "-c",
                    'default_permissions=":workspace"',
                    "-c",
                    "project_doc_max_bytes=65536",
                    "-c",
                    "skills.include_instructions=true",
                ]
            if condition == "profile-skill-disabled":
                index = invocation.index("exec")
                profile_path_option = json.dumps(str(profile_skill))
                invocation[index:index] = ["-c", f"skills.config=[{{path={profile_path_option},enabled=false}}]"]
            invocation[-1] = prompt
            process = capture(current, invocation, destination)
        write_json(destination / "transport.json", {"listener_stopped": True, "rejected_requests": peer.rejected})
        if peer.request is None or not exited_cleanly(process) or peer.rejected:
            raise ValueError("The native client did not complete the scripted prompt control")
        with (destination / "request.native.json").open("xb") as file:
            file.write(peer.request)
    profile_skill.unlink()
    sealed = output / "sealed.txt"
    context.controller_environment["PARENT_CANARY"] = "owned parent-only marker"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(2)
        listener.settimeout(3)
        wire = {"CONTROL_SEALED": str(sealed), "CONTROL_PORT": str(listener.getsockname()[1])}
        host_environment = dict(context.controller_environment)
        try:
            context.controller_environment.update(wire)
            for directory, _, argv in _host_probes(python, shell, probe):
                sealed.write_text("owned control", encoding="utf-8")
                destination = output / directory
                process = capture(context, argv, destination)
                write_json(destination / "command.json", {"command": argv})
                if not exited_cleanly(process):
                    raise ValueError(f"{directory} failed before native command qualification")
                connection, _ = listener.accept()
                connection.close()
                checked_path(workspace / "owned-write").unlink()
        finally:
            context.controller_environment.clear()
            context.controller_environment.update(host_environment)
        sealed.write_text("owned control", encoding="utf-8")
        command_control(
            context, probe_command(python, shell, probe), output / "native-command", environment_overrides=wire
        )
    with checked_path(probe).open("rb") as source:
        (output / "native-command/probe-after.native").write_bytes(source.read(len(PROBE.encode("utf-8")) + 1))
    checks = observed_checks(output)
    checks["sources_unchanged"] = sources() == initial
    return {
        "schema_version": 3,
        "checks": checks,
        "ok": all(checks.values()),
        "complete_trial_boundary_qualified": False,
        "model_inferences": 0,
        "source_sha256": initial,
        "cli": str(cli),
        "cli_sha256": digest(cli),
        "python": str(python),
        "python_sha256": digest(python),
        "shell": str(shell),
        "shell_sha256": digest(shell),
        "git": str(git),
        "git_sha256": initial_git,
        "workspace": str(workspace),
        "codex_home": context.controller_environment["CODEX_HOME"],
        "evidence_sha256": {name: digest(output / name) for name in EVIDENCE_NAMES},
    }


def check(output: Path) -> dict[str, Any]:
    record = strict_json((output / "qualification.json").read_text(encoding="utf-8"))
    if not isinstance(record, dict) or any(
        not isinstance(record.get(key), dict) for key in ("checks", "evidence_sha256", "source_sha256")
    ):
        raise ValueError("Invalid qualification record")
    errors = []
    if (
        type(record.get("schema_version")) is not int
        or record.get("schema_version") != 3
        or record.get("complete_trial_boundary_qualified") is not False
        or type(record.get("model_inferences")) is not int
        or record.get("model_inferences") != 0
    ):
        errors.append("invalid context-only qualification scope")
    recorded_sources = record["source_sha256"]
    current_sources = sources()
    changed_sources = sorted(
        name
        for name in recorded_sources.keys() | current_sources.keys()
        if name not in current_sources or recorded_sources.get(name) != current_sources[name]
    )
    if changed_sources:
        errors.append("Context qualification sources changed in " + ", ".join(changed_sources))
    binding = strict_json((output / "source-binding.json").read_text(encoding="utf-8"))
    if not isinstance(binding, dict) or any(
        binding.get(key) != record.get(key)
        for key in ("source_sha256", "cli", "python", "shell", "git", "git_sha256", "workspace", "codex_home")
    ):
        errors.append("native source binding disagrees with its qualification record")
    for key in ("cli", "python", "shell", "git"):
        if digest(checked_path(Path(record[key]))) != record[key + "_sha256"]:
            errors.append(key + " executable changed")
    if set(record["evidence_sha256"]) != set(EVIDENCE_NAMES):
        errors.append("native evidence set is incomplete or unexpected")
    for name, expected in record["evidence_sha256"].items():
        target = checked_path(output / name)
        if not target.is_relative_to(output.resolve()) or digest(target) != expected:
            errors.append("native evidence changed: " + name)
    recomputed = observed_checks(output)
    recomputed["sources_unchanged"] = not changed_sources and sources() == current_sources
    if (
        record.get("ok") is not True
        or record.get("checks") != recomputed
        or any(type(value) is not bool for value in record.get("checks", {}).values())
        or not all(value is True for value in recomputed.values())
    ):
        errors.append("one or more native context controls failed")
    return {"ok": not errors, "errors": errors, "complete_trial_boundary_qualified": False, "model_inferences": 0}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", type=Path)
    parser.add_argument("--python", type=Path)
    parser.add_argument("--git", type=Path)
    parser.add_argument("--readable-root", type=Path, action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.check:
            record = check(checked_path(args.output))
        else:
            if args.cli is None or args.python is None or args.git is None:
                raise ValueError("Explicit CLI, Python and Git executables are required")
            record = qualify(args.cli, args.python, tuple(args.readable_root), args.output, git=args.git)
        print(
            json.dumps(
                record
                if args.json
                else {key: record[key] for key in ("ok", "complete_trial_boundary_qualified", "model_inferences")}
            )
        )
        return 0 if record["ok"] else 1
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)], "complete_trial_boundary_qualified": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
