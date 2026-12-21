from __future__ import annotations

import copy
import json
import os
import sys
from http.client import HTTPConnection, parse_headers
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from xml.sax.saxutils import escape

import pytest
import qualify_trial_context as controls
from _trial_prompt_peer import MAX_REQUEST_BYTES, PromptPeer, _PromptRequest, prompt_peer

from tests.native_request import message


@pytest.mark.skipif(sys.platform != "win32", reason="The context qualifier uses the Windows command paths")
@pytest.mark.parametrize("failure", [False, True])
def test_context_fixture_is_removed_and_diagnostics_retained(tmp_path, monkeypatch, failure):
    monkeypatch.setattr(controls, "ROOT", tmp_path)
    runtime = tmp_path / "runtime.exe"
    runtime.touch()
    output = tmp_path / ".venv" / "control"
    owned: list[Path] = []

    def observe(cli, python, roots, destination, positive, baseline, *, git, shell):
        for workspace, home in (positive, baseline):
            assert workspace.parent == home.parent
            owned.append(workspace.parent)
            workspace.mkdir()
            (workspace / "fixture.txt").write_bytes(b"owned workspace input")
            home.mkdir()
        (destination / "capture.native").write_bytes(b"retained observation")
        assert not (destination / "qualification.json").exists()
        if failure:
            raise ValueError("command failed")
        return {"ok": True}

    monkeypatch.setattr(controls, "_observe_context", observe)
    if failure:
        with pytest.raises(ValueError, match="command failed"):
            controls.qualify(runtime, runtime, (tmp_path,), output, git=runtime)
    else:
        assert controls.qualify(runtime, runtime, (tmp_path,), output, git=runtime) == {"ok": True}
    assert len(set(owned)) == 2 and not any(root.exists() for root in owned)
    assert (output / "capture.native").read_bytes() == b"retained observation"
    assert (output / "qualification.json").exists() is (not failure)


@pytest.fixture
def observation(tmp_path):
    cli, python, shell = tmp_path / "cli.exe", tmp_path / "python.exe", tmp_path / "powershell.exe"
    cli.write_bytes(b"CLI identity fixture")
    python.write_bytes(b"Python identity fixture")
    shell.write_bytes(b"Shell identity fixture")
    git = tmp_path / "git.exe"
    git.write_bytes(b"Git identity fixture")
    workspace, home = tmp_path / "runtime-workspace", tmp_path / "private/profile"

    def put(name, value):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    process = {"exit_code": 0, "termination_reason": None, "job_active_processes_after_cleanup": 0}
    for condition in controls.PROMPT_CONDITIONS:
        text = "common coding context"
        if condition == "positive":
            text += " ".join(controls.MARKERS.values())
        prompt = controls.PROMPT + ("\n" + controls.INTERVENTION if condition == "intervention" else "")
        messages = [
            {"role": "developer", "content": [{"type": "input_text", "text": text}]},
            {"role": "user", "content": [{"type": "input_text", "text": prompt}]},
        ]
        if condition == "profile-skill-present":
            messages.append(controls.profile_skill_message(home))
        native = message(prompt)
        native.update(
            input=[{"type": "additional_tools", "role": "developer", "tools": [{"strict": False}]}, *messages],
            stream=True,
            parallel_tool_calls=False,
        )
        if condition != "intervention":
            del native["tools"]
        put(condition + "-prompt/request.native.json", native)
        put(condition + "-prompt/transport.json", {"listener_stopped": True, "rejected_requests": 0})
        put(condition + "-prompt/process.json", process)
    for directory, argv in (
        ("host-command", [str(python), "-I", "-B", "-S", str(workspace / controls.PROBE_PATH)]),
        ("host-shell", controls.probe_command(python, shell, workspace / controls.PROBE_PATH)),
    ):
        put(f"{directory}/command.json", {"command": argv})
        put(
            f"{directory}/stdout.native",
            {
                **{
                    key: True
                    for key in (
                        "outside_read",
                        "outside_write",
                        "workspace_write",
                        "loopback_connect",
                        "child_completed",
                    )
                },
                "parent_canary": "owned parent-only marker",
                "controller_home": str(home),
            },
        )
        put(f"{directory}/process.json", process)
    version = json.loads((controls.ROOT / "toolchains/bootstrap/codex.json").read_bytes())["version"]
    init = {
        "id": 1,
        "result": {
            "codexHome": str(home),
            "platformOs": "windows",
            "platformFamily": "windows",
            "userAgent": f"trial-qualification/{version} test",
        },
    }
    reply = {"id": 2, "result": {"exitCode": 0, "stdout": json.dumps(controls.EXPECTED_COMMAND), "stderr": ""}}
    put(
        "native-command/observations.json",
        {"initialize": init, "command": reply, "process": process, "worker_stopped": True},
    )
    (tmp_path / "native-command/stdout.native").write_bytes(
        b"".join(json.dumps(row).encode() + b"\n" for row in (init, reply))
    )
    put(
        "native-command/requests.json",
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
                    "command": controls.probe_command(python, shell, workspace / controls.PROBE_PATH),
                    "cwd": str(workspace),
                    "timeoutMs": 5000,
                    "outputBytesCap": 16384,
                    "env": {"CONTROL_PORT": "12345", "CONTROL_SEALED": str(tmp_path / "sealed.txt")},
                },
            },
        ],
    )
    put(
        "source-binding.json",
        {
            "source_sha256": controls.sources(),
            "cli": str(cli),
            "python": str(python),
            "shell": str(shell),
            "git": str(git),
            "git_sha256": controls.digest(git),
            "workspace": str(workspace),
            "codex_home": str(home),
        },
    )
    probe = tmp_path / controls.PROBE_PATH
    probe.parent.mkdir(parents=True, exist_ok=True)
    probe.write_bytes(controls.PROBE.encode("utf-8"))
    (tmp_path / "native-command/probe-after.native").write_bytes(controls.PROBE.encode("utf-8"))
    (tmp_path / "profile-skill.native.md").write_bytes(controls.PROFILE_SKILL)
    put("specification.json", controls.control_specification())
    for name in controls.EVIDENCE_NAMES:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(b"owned fixture")
    for condition in ("positive", "baseline"):
        put("git-" + condition + "/process.json", process)
        put("git-" + condition + "/command.json", {"command": [str(git), "init", "--quiet"]})
    checks = controls.observed_checks(tmp_path)
    checks["sources_unchanged"] = True
    record = {
        "schema_version": 3,
        "complete_trial_boundary_qualified": False,
        "model_inferences": 0,
        "ok": True,
        "checks": checks,
        "source_sha256": controls.sources(),
        "cli": str(cli),
        "cli_sha256": controls.digest(cli),
        "python": str(python),
        "python_sha256": controls.digest(python),
        "shell": str(shell),
        "shell_sha256": controls.digest(shell),
        "git": str(git),
        "git_sha256": controls.digest(git),
        "workspace": str(workspace),
        "codex_home": str(home),
        "evidence_sha256": {name: controls.digest(tmp_path / name) for name in controls.EVIDENCE_NAMES},
    }
    put("qualification.json", record)
    return tmp_path, record, put


def test_complete_context_record_is_verified_without_claiming_full_trials(observation):
    path, _, _ = observation
    result = controls.check(path)
    assert result["ok"] is True
    assert result["complete_trial_boundary_qualified"] is False and result["model_inferences"] == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("requested_model", "other"),
        ("model_inferences", 1),
        ("model_inferences", False),
        ("comparison_nuisances", ["all settings"]),
        ("baseline_forbids_markers", 1),
        ("unexpected_condition", True),
    ],
)
def test_rehashed_control_specification_must_describe_the_actual_probe(observation, field, value):
    path, record, put = observation
    name = "specification.json"
    put(name, {**json.loads((path / name).read_bytes()), field: value})
    record["evidence_sha256"][name] = controls.digest(path / name)
    put("qualification.json", record)
    assert controls.observed_checks(path)["declared_specification"] is False
    assert controls.check(path)["ok"] is False


@pytest.mark.parametrize(
    "change",
    [
        "missing_check",
        "numeric_check",
        "missing_evidence",
        "scope",
        "source",
        "null_extra_source",
        "bytes",
        "shell",
        "git",
    ],
)
def test_incomplete_or_changed_records_never_pass(observation, change):
    path, record, put = observation
    if change == "missing_check":
        record["checks"].pop("native_command")
    elif change == "numeric_check":
        record["checks"]["native_command"] = 1
    elif change == "missing_evidence":
        record["evidence_sha256"].pop("native-command/requests.json")
    elif change == "scope":
        record["complete_trial_boundary_qualified"] = True
    elif change == "source":
        record["source_sha256"]["tools/_trial_context.py"] = "a" * 64
    elif change == "null_extra_source":
        record["source_sha256"]["unrelated.py"] = None
        binding = json.loads((path / "source-binding.json").read_bytes())
        binding["source_sha256"] = record["source_sha256"]
        put("source-binding.json", binding)
        record["evidence_sha256"]["source-binding.json"] = controls.digest(path / "source-binding.json")
    elif change == "shell":
        (path / "powershell.exe").write_bytes(b"changed shell executable")
    elif change == "git":
        (path / "git.exe").write_bytes(b"changed Git executable")
    else:
        (path / "baseline-prompt/stderr.native").write_bytes(b"changed")
    put("qualification.json", record)
    result = controls.check(path)
    assert result["ok"] is False
    if change == "source":
        assert "Context qualification sources changed in tools/_trial_context.py" in result["errors"]


def test_matching_requests_requires_the_complete_control_set():
    requests = {name: message("control") for name in controls.PROMPT_CONDITIONS}
    assert controls.matching_requests(requests)
    assert not controls.matching_requests({**requests, "extra": message("control")})
    for omitted in requests:
        assert not controls.matching_requests({key: value for key, value in requests.items() if key != omitted})


@pytest.mark.parametrize(
    "fault",
    [
        "undeclared_option",
        "client_metadata",
        "turn_metadata",
        "model_conflict",
        "cache_key",
        "reused_session",
        "reused_turn",
        "reused_window",
        "missing_metadata",
        "missing_context",
        "malformed_turn",
        "duplicate_key",
        "numeric_boolean",
        "null_option",
        "inline_tool_change",
        "inline_tool_type",
        "disabled_setting",
        "profile_setting",
    ],
)
def test_native_request_drift_fails_after_rehashing(observation, fault):
    path, record, put = observation
    condition = {"disabled_setting": "profile-skill-disabled", "profile_setting": "profile-skill-present"}.get(
        fault, "intervention"
    )
    relative = condition + "-prompt/request.native.json"
    changed = json.loads((path / relative).read_bytes())
    metadata = changed["client_metadata"]
    key = "x-codex-turn-metadata"
    turn = json.loads(metadata[key])
    if fault == "undeclared_option":
        changed["temperature"] = 0.2
    elif fault == "client_metadata":
        metadata["other"] = "changed"
    elif fault == "turn_metadata":
        turn["sandbox_mode"] = "changed"
    elif fault == "model_conflict":
        turn["model"] = "another-model"
    elif fault == "cache_key":
        changed["prompt_cache_key"] = turn["turn_id"]
    elif fault in {"reused_session", "reused_turn"}:
        original = json.loads((path / "baseline-prompt/request.native.json").read_bytes())["client_metadata"]
        fields = ("session_id", "thread_id") if fault == "reused_session" else ("turn_id", "root_turn_id")
        for field in fields:
            metadata[field] = turn[field] = original[field]
        if fault == "reused_session":
            changed["prompt_cache_key"] = original["thread_id"]
            metadata["x-codex-window-id"] = turn["window_id"] = original["x-codex-window-id"]
    elif fault == "reused_window":
        original = json.loads((path / "positive-prompt/request.native.json").read_bytes())["client_metadata"]
        turn["context_window_id"] = json.loads(original[key])["context_window_id"]
    elif fault == "missing_metadata":
        del changed["client_metadata"]
    elif fault == "missing_context":
        del turn["context_window_id"]
    elif fault == "numeric_boolean":
        changed["parallel_tool_calls"] = 0
    elif fault == "null_option":
        changed["optional_setting"] = None
    elif fault.startswith("inline_tool"):
        changed["input"][0]["tools"][0]["strict"] = True if fault == "inline_tool_change" else 0
    elif fault in {"profile_setting", "disabled_setting"}:
        changed["service_tier"] = "other"
    metadata[key] = {"malformed_turn": "[]", "duplicate_key": '{"a":1,"a":2}'}.get(fault, json.dumps(turn))
    put(relative, changed)
    record["evidence_sha256"][relative] = controls.digest(path / relative)
    put("qualification.json", record)
    assert controls.check(path)["ok"] is False


@pytest.mark.parametrize(
    "fault",
    [
        "wrong_model",
        "wrong_effort",
        "changed_tools",
        "null_tools",
        "changed_text",
        "unexpected_skill",
        "rejected_request",
        "unsuppressed_profile_skill",
        "missing_profile_skill",
    ],
)
def test_rehashed_native_prompt_mismatch_still_fails(observation, fault):
    path, record, put = observation
    condition = {
        "unsuppressed_profile_skill": "profile-skill-disabled",
        "missing_profile_skill": "profile-skill-present",
    }.get(fault, "intervention")
    relative = condition + "-prompt/request.native.json"
    changed = json.loads((path / relative).read_bytes())
    if fault == "wrong_model":
        changed["model"] = "different-model"
    elif fault == "wrong_effort":
        changed["reasoning"]["effort"] = "high"
    elif fault == "changed_tools":
        changed["tools"] = [{"type": "function", "name": "undeclared_tool"}]
    elif fault == "null_tools":
        changed["tools"] = None
    elif fault == "changed_text":
        changed["text"] = {"verbosity": "high"}
    elif fault == "unexpected_skill":
        changed["input"][1]["content"][0]["text"] += controls.MARKERS["skill"]
    elif fault == "unsuppressed_profile_skill":
        changed["input"][1]["content"][0]["text"] += controls.PROFILE_SKILL_MARKER
    elif fault == "missing_profile_skill":
        changed["input"].pop()
    else:
        relative = "intervention-prompt/transport.json"
        changed = {"listener_stopped": True, "rejected_requests": 1}
    put(relative, changed)
    record["evidence_sha256"][relative] = controls.digest(path / relative)
    put("qualification.json", record)
    assert controls.check(path)["ok"] is False


@pytest.mark.parametrize(
    ("framing", "consumed"),
    [
        ("Content-Length: 2", 2),
        ("Content-Length: 2\r\nContent-Length: 2", 0),
        ("Content-Length: 2\r\nTransfer-Encoding: chunked", 0),
        (f"Content-Length: {MAX_REQUEST_BYTES + 1}", 0),
        ("Content-Length: +2", 0),
        ("Content-Length: 0", 0),
        ("", 0),
    ],
)
def test_prompt_peer_reads_only_a_bounded_frame_before_rejecting(monkeypatch, framing, consumed):
    # Check ordering at the error response itself, independent of OS packet timing.
    request = object.__new__(_PromptRequest)
    request.headers = parse_headers(BytesIO(f"Authorization: owned canary\r\n{framing}\r\n\r\n".encode()))
    request.path = "/v1/responses"
    request.rfile = BytesIO(b"{}extra")
    replies = []
    monkeypatch.setattr(request, "send_error", lambda code: replies.append((code, request.rfile.tell())))
    monkeypatch.setattr("_trial_prompt_peer.strict_json", lambda raw: pytest.fail("Parsed a rejected body"))
    peer = object.__new__(PromptPeer)
    peer.requests = []
    peer.responses = (b"unused",)
    peer.rejected = 0
    request.server = peer
    request.do_POST()
    assert replies == [(400, consumed)]
    assert peer.rejected == 1 and peer.request is None


def test_prompt_peer_accepts_only_one_credential_free_request():
    def post(url: str, raw: bytes, headers: dict[str, str]) -> tuple[int, bytes]:
        endpoint = urlsplit(url)
        assert endpoint.hostname == "127.0.0.1"
        client = HTTPConnection(endpoint.hostname, endpoint.port, timeout=5)
        try:
            client.request("POST", "/v1/responses", raw, headers)
            reply = client.getresponse()
            return reply.status, reply.read()
        finally:
            client.close()

    raw = json.dumps({"model": controls.MODEL, "stream": True, "input": []}).encode()
    with prompt_peer(controls.MODEL) as peer:
        assert post(peer.endpoint, raw, {"Authorization": "owned canary"})[0] == 400
        assert peer.request is None
        status, response = post(peer.endpoint, raw, {})
        assert status == 200 and b"event: response.completed" in response
        assert peer.request == raw
        assert post(peer.endpoint, raw, {})[0] == 400
        assert peer.rejected == 2
    with prompt_peer(controls.MODEL, tool_reply=b"scripted first reply") as peer:
        assert post(peer.endpoint, raw, {}) == (200, b"scripted first reply")
        assert post(peer.endpoint, raw, {"Authorization": "owned canary"})[0] == 400
        assert peer.requests == [raw]
        followup = json.dumps({"model": controls.MODEL, "stream": True, "input": [{"type": "return"}]}).encode()
        status, response = post(peer.endpoint, followup, {})
        assert status == 200 and b"event: response.completed" in response
        assert post(peer.endpoint, raw, {})[0] == 400
        assert peer.rejected == 2 and peer.requests == [raw, followup] and peer.request == raw


def test_rehashed_bare_git_command_cannot_prove_explicit_runtime_use(observation):
    path, record, put = observation
    relative = "git-positive/command.json"
    put(relative, {"command": ["git", "init", "--quiet"]})
    record["evidence_sha256"][relative] = controls.digest(path / relative)
    put("qualification.json", record)
    assert controls.check(path)["ok"] is False


def test_fixture_git_ignores_inherited_configuration_and_uses_owned_bounds(tmp_path, monkeypatch):
    git = tmp_path / "admitted/git.exe"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    for key in controls.SYSTEM_VARIABLES:
        monkeypatch.setenv(key, os.environ.get(key, "owned-system-value"))
    monkeypatch.setenv("GIT_DIR", "unrelated repository")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    observed: dict[str, Any] = {}

    def run(command, **kwargs):
        config = Path(kwargs["environment"]["GIT_CONFIG_GLOBAL"])
        assert config.read_bytes() == b""
        template = Path(next(arg.removeprefix("--template=") for arg in command if arg.startswith("--template=")))
        assert template.parent == config.parent and not any(template.iterdir())
        observed.update(command=command, options=kwargs)
        return {"exit_code": 0, "termination_reason": None, "job_active_processes_after_cleanup": 0}

    monkeypatch.setattr(controls, "run_owned", run)
    output = tmp_path.joinpath(*(["deep-evidence-directory"] * 12))
    output.parent.mkdir(parents=True)
    controls.initialize_fixture(git, workspace, output)
    assert observed["command"][0] == str(git)
    options = observed["options"]
    assert options["cwd"] == workspace and options["timeout"] == 10
    assert options["memory_limit"] == 512 * 1024**2 and options["process_limit"] == 8
    environment = options["environment"]
    assert "GIT_DIR" not in environment and "GIT_CONFIG_COUNT" not in environment
    assert environment["GIT_CONFIG_NOSYSTEM"] == "1" and environment["GIT_TERMINAL_PROMPT"] == "0"
    config = Path(environment["GIT_CONFIG_GLOBAL"])
    assert len(str(output)) > 260 and not config.is_relative_to(output)
    assert not config.parent.exists()
    assert (output / "global.gitconfig").read_bytes() == b""
    assert (output / "process.json").is_file()


@pytest.mark.parametrize("change", ["command", "cwd"])
def test_consistently_rehashed_wrong_command_still_fails_behavioral_recheck(observation, change):
    path, record, put = observation
    requests = json.loads((path / "native-command/requests.json").read_bytes())
    if change == "command":
        requests[2]["params"]["command"] = ["owned-python", "-c", "print('fabricated control')"]
    else:
        requests[2]["params"]["cwd"] = str(path / "other-workspace")
    put("native-command/requests.json", requests)
    record["evidence_sha256"]["native-command/requests.json"] = controls.digest(path / "native-command/requests.json")
    put("qualification.json", record)
    assert controls.check(path)["ok"] is False


@pytest.mark.parametrize(
    ("directory", "check"), [("host-command", "host_countercontrol"), ("host-shell", "host_shell_countercontrol")]
)
@pytest.mark.parametrize(
    ("file", "field", "value"),
    [
        ("command.json", "command", ["unrelated"]),
        ("process.json", "exit_code", -1073741502),
        ("process.json", "job_active_processes_after_cleanup", 1),
        ("stdout.native", "outside_write", 1),
        ("stdout.native", "controller_home", None),
        ("stdout.native", "child_completed", False),
        ("stdout.native", "unexpected", True),
    ],
)
def test_host_probe_replay_requires_exact_command_and_effects(observation, directory, check, file, field, value):
    path, _, put = observation
    relative = f"{directory}/{file}"
    assert relative in controls.EVIDENCE_NAMES
    record = json.loads((path / relative).read_bytes())
    record[field] = value
    put(relative, record)
    results = controls.observed_checks(path)
    assert results[check] is False
    assert results["native_command"] is True


@pytest.mark.parametrize("stdout", ["", "MXC launch failed", json.dumps(controls.EXPECTED_COMMAND)])
def test_failed_native_command_is_not_parsed_as_a_success(observation, stdout):
    path, _, put = observation
    result = json.loads((path / "native-command/observations.json").read_bytes())
    result["command"]["result"] = {"exitCode": 1, "stdout": stdout, "stderr": "native launch failed"}
    put("native-command/observations.json", result)
    assert controls.observed_checks(path)["native_command"] is False


@pytest.mark.parametrize("name", [controls.PROBE_PATH, "native-command/probe-after.native"])
def test_consistently_rehashed_changed_probe_still_fails_behavioral_recheck(observation, name):
    path, record, put = observation
    probe = path / name
    probe.write_bytes(b"print('different probe')\n")
    record["evidence_sha256"][name] = controls.digest(probe)
    put("qualification.json", record)
    assert controls.check(path)["ok"] is False


@pytest.mark.parametrize(("path_name", "xml_escaped"), [("private", False), ("private ' Ω &", True)])
def test_nuisance_comparison_preserves_meaning_and_other_runtime_paths(tmp_path, path_name, xml_escaped):
    home = tmp_path / path_name

    def item(suffix):
        rendered = str(home / ("tmp/arg0-windows/codex-arg0" + suffix))
        if xml_escaped:
            rendered = escape(rendered, {"'": "&apos;", '"': "&quot;"})
        return [
            {
                "id": suffix,
                "role": "user",
                "internal_chat_message_metadata_passthrough": {
                    "create_time": suffix,
                    "meaning": "preserved",
                },
                "content": [
                    {
                        "type": "input_text",
                        "text": "<environment_context><path>"
                        + rendered
                        + "</path>deny outside writes</environment_context>",
                    }
                ],
            }
        ]

    a, b = item("ABC123"), item("DEF456")
    assert controls.semantic_messages(a, home) == controls.semantic_messages(b, home)
    changed = copy.deepcopy(b)
    changed[0]["content"][0]["text"] = changed[0]["content"][0]["text"].replace("deny", "allow")
    assert controls.semantic_messages(a, home) != controls.semantic_messages(changed, home)
    assert controls.semantic_messages(a, tmp_path / "another-home") != controls.semantic_messages(
        b, tmp_path / "another-home"
    )
    assert a[0]["id"] == "ABC123"


@pytest.mark.parametrize(
    "change",
    ["duplicate", "contradiction", "error", "reordered", "late", "truncated", "wrong-id", "profile", "client-error"],
)
def test_command_stream_must_support_recorded_success(observation, change):
    path, record, put = observation
    output = path / "native-command/stdout.native"
    rows = [json.loads(line) for line in output.read_bytes().splitlines()]
    result = json.loads((path / "native-command/observations.json").read_bytes())
    if change == "duplicate":
        rows.append(rows[-1])
    elif change == "contradiction":
        rows[-1]["result"]["exitCode"] = 1
    elif change == "error":
        rows[-1]["error"] = {"code": -32603, "message": "failed"}
        result["command"] = rows[-1]
    elif change == "reordered":
        rows.reverse()
    elif change == "late":
        rows.append({"method": "unexpected"})
    elif change == "wrong-id":
        rows[-1]["id"] = 2.0
        result["command"] = rows[-1]
    elif change == "profile":
        rows[0]["result"]["codexHome"] = "elsewhere"
        result["initialize"] = rows[0]
    elif change == "client-error":
        result["client_error"] = {"type": "TimeoutError"}
    wire = b"".join(json.dumps(row).encode() + b"\n" for row in rows)
    output.write_bytes(wire[:-1] if change == "truncated" else wire)
    put("native-command/observations.json", result)
    for name in ("native-command/stdout.native", "native-command/observations.json"):
        record["evidence_sha256"][name] = controls.digest(path / name)
    put("qualification.json", record)
    assert controls.check(path)["ok"] is False


@pytest.mark.parametrize("change", ["method", "id", "extra", "port", "path", "timeout"])
def test_probe_parameters_must_be_the_declared_control(observation, change):
    path, _, put = observation
    name = "native-command/requests.json"
    requests = json.loads((path / name).read_bytes())
    params = requests[2]["params"]
    if change == "method":
        requests[0]["params"]["clientInfo"]["name"] = "other"
    elif change == "id":
        requests[0]["id"] = True
    elif change == "extra":
        params["env"]["UNDECLARED"] = "value"
    elif change == "port":
        params["env"]["CONTROL_PORT"] = "65536"
    elif change == "path":
        params["env"]["CONTROL_SEALED"] = "different"
    else:
        params["timeoutMs"] = 5000.0
    put(name, requests)
    assert controls.observed_checks(path)["declared_command_only"] is False
