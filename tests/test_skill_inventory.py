from __future__ import annotations

import hashlib
import json
import sys
import tomllib
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import _trial_rpc as rpc
import pytest
import qualify_skill_inventory as probe
from _trial_context import TrialContext

from tests.native_request import message

CLEAN = {"exit_code": 0, "job_active_processes_after_cleanup": 0}


def test_native_discovery_guide_tracks_the_runtime_pin():
    root = Path(__file__).resolve().parents[1]
    pin = json.loads((root / "toolchains/bootstrap/codex.json").read_bytes())
    guide = (root / "docs/native-benchmark-controller.md").read_text(encoding="utf-8")
    target = f"https://github.com/openai/codex/blob/{pin['source_commit']}/codex-rs/ext/skills/src/host_roots.rs"
    links = [line for line in guide.splitlines() if "/host_roots.rs" in line]
    assert links and all(target in line for line in links)


def result(root, skills):
    row = {"cwd": str(root), "errors": [], "skills": skills}
    return {
        "initialize": {"id": 1, "result": {}},
        "inventory": {"id": 2, "result": {"data": [row]}},
        "worker_stopped": True,
        "process": CLEAN.copy(),
    }


def client_identity(profile):
    pin = json.loads((Path(__file__).resolve().parents[1] / "toolchains/bootstrap/codex.json").read_bytes())
    return {
        "codexHome": str(profile),
        "userAgent": f"trial-qualification/{pin['version']} (fixture)",
        "platformFamily": "windows",
        "platformOs": "windows",
    }


@pytest.mark.parametrize(
    "change",
    [
        "summary",
        "details",
        "other_folder",
        "enabled",
        "unknown",
        "duplicate",
        "repeat_status",
        "changed_wire_type",
        "reordered",
        "late",
        "truncated",
        "home",
        "version",
        "os",
    ],
)
def test_inventory_checks_complete_client_stream(tmp_path, monkeypatch, change):
    profile = tmp_path / "Profile"
    project = tmp_path / "Fixture Ω"
    ctx = TrialContext(tmp_path, project, tmp_path / "cli", tmp_path / "python", (), {"CODEX_HOME": str(profile)}, {})
    observed = result(project, [])
    init = observed["initialize"]["result"]
    init.update(client_identity(profile))
    trust_key = "".join(c.lower() if c.isascii() else c for c in str(project))
    warning = {
        "summary": (
            "Project-local config, hooks, and exec policies are disabled in the following folders until the project "
            f"is trusted, but skills still load.\n    1. {project / '.codex'}\n"
            f"       To load project-local config, hooks, and exec policies, add {trust_key} as a "
            f"trusted project in {profile / 'config.toml'}.\n"
        ),
        "details": None,
    }
    status = {"status": "disabled"}
    rows = [
        observed["initialize"],
        {"method": "configWarning", "params": warning},
        {"method": "remoteControl/status/changed", "params": status},
        observed["inventory"],
    ]
    monkeypatch.setattr(rpc, "options", lambda *_: [])
    monkeypatch.setattr(rpc, "_exchange", lambda *_: observed)

    def replay(tail=b""):
        (tmp_path / "stdout.native").write_bytes(b"".join(json.dumps(r).encode() + b"\n" for r in rows) + tail)
        capture = rpc.skill_inventory_control(ctx, tmp_path, "model", "high", ())
        return probe.inventory(capture, project)

    assert replay().enabled == 0
    notices = rows[1:3]
    del rows[1:3]
    assert replay().enabled == 0
    rows[1:1] = notices
    match change:
        case "summary":
            warning["summary"] = "Client ignored settings"
        case "details":
            warning["details"] = "Additional configuration loaded"
        case "other_folder":
            warning["summary"] = str(warning["summary"]).replace(".codex", ".other")
        case "enabled":
            status["status"] = "enabled"
        case "unknown":
            rows.insert(1, {"method": "newEvent", "params": {}})
        case "duplicate":
            rows[1] = rows[0]
        case "repeat_status":
            rows[1] = rows[2]
        case "changed_wire_type":
            rows[0] = dict(rows[0], id=True)
        case "reordered":
            rows.reverse()
        case "late":
            rows[-2:] = reversed(rows[-2:])
        case "home":
            init["codexHome"] = str(tmp_path)
        case "version":
            init["userAgent"] = "trial-qualification/0.0.0 (fixture)"
        case "os":
            init["platformOs"] = "linux"
    with pytest.raises(ValueError):
        replay(b'{"id":' if change == "truncated" else b"")


def skill(root, name="example", **kwargs):
    return {"name": name, "scope": "user", "path": str(root / name / "SKILL.md"), "enabled": False, **kwargs}


def test_disable_rules_preserve_exact_names_and_do_not_change_profiles():
    names = ('a"b', "Ω", "abc", "Ω", "😎")
    flag, encoded = rpc.disabled_skills(names)
    assert flag == "-c"
    assert tomllib.loads(encoded)["skills"]["config"] == [{"name": n, "enabled": False} for n in sorted(set(names))]
    assert rpc.disabled_skills(()) == []
    with pytest.raises(ValueError):
        rpc.disabled_skills(("line\nbreak",))
    rpc.check_invocation(["a" * 32766])
    with pytest.raises(ValueError):
        rpc.check_invocation(["😎" * 16383 + "b"])
    with pytest.raises(ValueError):
        rpc.check_invocation(["a " * 16383])


def test_inventory_normalizes_order_but_preserves_namesakes(tmp_path):
    a = skill(tmp_path)
    b = skill(tmp_path / "other", scope="repo")
    frozen = probe.inventory(result(tmp_path, [dict(a, enabled=True), b]), tmp_path)
    assert frozen.names == ("example",) and frozen.enabled == 1
    frozen.require_disabled(probe.inventory(result(tmp_path, [b, a]), tmp_path))
    for skills in (
        [a],
        [b],
        [a, b, skill(tmp_path, "new")],
        [a, dict(b, description="changed")],
        [a, dict(b, enabled=True)],
    ):
        with pytest.raises(probe.InventoryChanged):
            frozen.require_disabled(probe.inventory(result(tmp_path, skills), tmp_path))


@pytest.mark.parametrize(
    "fault",
    [
        "cleanup",
        "worker",
        "exit",
        "client_error",
        "bool_id",
        "error",
        "duplicate",
        "wrong_root",
        "empty",
        "wrong_scope",
        "flag",
        "name",
        "relative",
        "traversal",
        "plugin",
        "missing_errors",
        "partial",
    ],
)
def test_bad_discovery_never_establishes_a_baseline(tmp_path, fault):
    item = skill(tmp_path)
    observed = result(tmp_path, [item])
    reply = observed["inventory"]
    rows = reply["result"]["data"]
    row = rows[0]
    if fault == "cleanup":
        observed["process"]["job_active_processes_after_cleanup"] = 1
    elif fault == "worker":
        observed["worker_stopped"] = False
    elif fault == "exit":
        observed["process"]["exit_code"] = False
    elif fault == "client_error":
        observed["client_error"] = {}
    elif fault == "bool_id":
        observed["initialize"]["id"] = True
    elif fault == "error":
        reply["error"] = {}
    elif fault == "duplicate":
        row["skills"].append(item.copy())
    elif fault == "wrong_root":
        row["cwd"] = str(tmp_path.parent)
    elif fault == "empty":
        rows.clear()
    elif fault == "wrong_scope":
        item["scope"] = "system"
    elif fault == "flag":
        item["enabled"] = 0
    elif fault == "name":
        item["name"] = " "
    elif fault == "relative":
        item["path"] = "local/SKILL.md"
    elif fault == "traversal":
        item["path"] = str(tmp_path / ".." / "foreign" / "SKILL.md")
    elif fault == "plugin":
        item["pluginId"] = "plugin"
    elif fault == "missing_errors":
        del row["errors"]
    else:
        row["errors"] = [{"message": "not all entries loaded"}]
    with pytest.raises(ValueError):
        probe.inventory(observed, tmp_path)


def test_inventory_rejects_repeated_startup_before_creating_any_skills(tmp_path, monkeypatch):
    context = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    original = probe.Inventory((), "empty", 0)
    captured = json.dumps(message(probe.PROMPT)).encode()
    calls = []

    def replay(context, output, names, prompt):
        calls.append(output.name)
        return captured

    monkeypatch.setattr(probe, "capture_prompt", replay)
    monkeypatch.setattr(probe, "discover", lambda *args: original)
    monkeypatch.setattr(probe, "guarded_inventory", lambda *args: nullcontext())
    monkeypatch.setattr(probe, "install_fixtures", lambda *args: pytest.fail("accepted replayed capture"))
    with pytest.raises(ValueError, match="reused"):
        probe.exercise_requests(context, tmp_path, original)
    assert calls == ["startup", "empty"]


def activation(tmp_path, *, replacement=False):
    request = message(probe.PROMPT)
    request["input"][0]["type"] = "message"
    markers = (probe.MARKERS[3 if replacement else 0], probe.MARKERS[1], probe.LAYER_MARKER)
    files = []
    for index, (name, marker) in enumerate(zip((probe.USER, probe.PROJECT, probe.PROJECT_LAYER), markers, strict=True)):
        file = probe.put_skill(tmp_path / str(index), name, marker)
        files.append(file)
        text = f"<skill>\n<name>{name}</name>\n<path>{file}</path>\n{file.read_text(encoding='utf-8')}\n</skill>"
        request["input"].insert(
            1, {"role": "user", "type": "message", "content": [{"type": "input_text", "text": text}]}
        )
    return request, tuple(files)


@pytest.mark.parametrize("positive_first", [False, True])
def test_control_identities_are_unique_across_nonadjacent_requests_and_local_to_one_run(tmp_path, positive_first):
    seen: probe.RequestIds = set()
    body, files = activation(tmp_path)
    raw = json.dumps(body).encode()
    plain = json.dumps(dict(body, input=body["input"][:1])).encode()

    def check(positive, ids):
        if positive:
            probe.verify_activation(raw, tmp_path, files, ids, replacement=False)
        else:
            probe.comparable(plain, tmp_path, probe.PROMPT, ids)

    check(positive_first, seen)
    probe.comparable(json.dumps(message(probe.PROMPT)).encode(), tmp_path, probe.PROMPT, seen)
    with pytest.raises(ValueError, match="reused"):
        check(not positive_first, seen)
    check(not positive_first, set())


@pytest.mark.parametrize("replacement", [False, True])
@pytest.mark.parametrize(
    "fault", ["marker_only", "wrong_path", "wrong_body", "prompt", "role", "extra", "duplicate", "stale", "leak"]
)
def test_activation_binds_the_complete_fixture_set(tmp_path, replacement, fault):
    body, files = activation(tmp_path, replacement=replacement)
    probe.verify_activation(json.dumps(body).encode(), tmp_path, files, set(), replacement=replacement)
    items = body["input"]
    entry = items[-1]["content"][0]
    if fault == "marker_only":
        entry["text"] = probe.MARKERS[3 if replacement else 0]
    elif fault == "wrong_path":
        entry["text"] = entry["text"].replace(str(files[0]), str(files[1]))
    elif fault == "wrong_body":
        entry["text"] = entry["text"].replace("description:", "other:")
    elif fault == "prompt":
        items[0]["content"][0]["text"] += " changed"
    elif fault == "role":
        items[1]["role"] = "assistant"
    elif fault == "extra":
        items.append(items[1])
    elif fault == "duplicate":
        items[1] = items[2]
    elif fault == "leak":
        items.insert(0, {"role": "developer", "content": probe.MARKERS[0]})
    else:
        replacement = not replacement
    with pytest.raises(ValueError, match="activation"):
        probe.verify_activation(json.dumps(body).encode(), tmp_path, files, set(), replacement=replacement)


def test_comparison_checks_final_message_and_preserves_every_other_setting(tmp_path):
    seen: probe.RequestIds = set()

    def compare(body, prompt=probe.PROMPT):
        return probe.comparable(json.dumps(body).encode(), tmp_path, prompt, seen)

    baseline = compare(message(probe.PROMPT))
    prompt = probe.PROMPT + probe.SUFFIX
    assert compare(message(prompt), prompt) == baseline
    assert compare(dict(message(probe.PROMPT), tools=[{}])) != baseline
    assert compare(dict(message(probe.PROMPT), instructions="unexpected")) != baseline
    assert compare(dict(message(probe.PROMPT), extra=False)) != baseline
    with pytest.raises(ValueError):
        compare(message(prompt))
    bad = message(probe.PROMPT)
    bad["client_metadata"]["thread_id"] = str(uuid4())
    with pytest.raises(ValueError):
        compare(bad)
    metadata = message(probe.PROMPT)
    key = "x-codex-turn-metadata"
    metadata["client_metadata"][key] = json.dumps({**json.loads(metadata["client_metadata"][key]), "unexpected": 1})
    assert compare(metadata) != baseline


@pytest.mark.parametrize("post", [False, True])
def test_snapshot_drift_prevents_launch_or_invalidates_result(tmp_path, monkeypatch, post):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    ctx.controller_environment["CODEX_HOME"] = str(ctx.home / "profile")
    monkeypatch.setattr(probe, "unchanged_trees", lambda roots, **kwargs: nullcontext([]))
    original = probe.Inventory(("a",), "before", 1)
    results = iter([probe.Inventory(("a",), "before", 0)] * int(post) + [probe.Inventory(("a", "b"), "after", 1)])
    launched = []

    @contextmanager
    def peer(model):
        yield SimpleNamespace(endpoint="scripted", rejected=0, request=b"{}")

    monkeypatch.setattr(probe, "prompt_peer", peer)
    monkeypatch.setattr(probe, "command", lambda *a, **kw: ["cli", "exec", "-"])

    def capture(context, argv, out, *, skill_discovery):
        assert skill_discovery
        launched.append(argv)
        out.mkdir()
        (out / "stderr.native").write_bytes(b"")
        return {
            **CLEAN,
            "active_process_limit": probe.SKILL_CAPTURE_PROCESS_LIMIT,
            "active_process_limit_observation": {"notification_observed": False, "error": None},
        }

    monkeypatch.setattr(probe, "capture", capture)
    monkeypatch.setattr(probe, "discover", lambda *a: next(results))
    with pytest.raises(probe.InventoryChanged):
        probe.request(ctx, tmp_path / "capture", original, "prompt", set())
    assert launched == ([["cli", *rpc.skill_control_options(ctx, original.names), "exec", "prompt"]] if post else [])


def test_cli_refuses_missing_qualification_without_claiming_admission(tmp_path, capsys):
    assert probe.main(["--qualification", str(tmp_path), "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is result["complete_trial_boundary_qualified"] is False
    assert result["model_inferences"] == 0


def test_anonymous_inventory_negotiates_a_reload_and_removes_host_metadata(tmp_path, monkeypatch):
    context = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})

    context.controller_environment["CODEX_HOME"] = str(context.home / "profile")

    def server(invocation, **streams):
        assert invocation[-6:] == [*rpc.skill_control_options(context, ("owned",)), "app-server", "--stdio"]
        assert json.loads(streams["stdin"].readline())["method"] == "initialize"
        initialize = {"id": 1, "result": client_identity(context.home / "profile")}
        streams["stdout"].write((json.dumps(initialize) + "\n").encode())
        assert json.loads(streams["stdin"].readline())["method"] == "initialized"
        assert json.loads(streams["stdin"].readline()) == {
            "id": 2,
            "method": "skills/list",
            "params": {"cwds": [str(context.workspace)], "forceReload": True},
        }
        reply = result(context.workspace, [skill(tmp_path, "owned")])["inventory"]
        streams["stdout"].write((json.dumps(reply) + "\n").encode())
        return CLEAN

    monkeypatch.setattr(rpc, "run_owned", server)
    snapshot = probe.discover(context, tmp_path, ("owned",))
    assert snapshot.names == ("owned",) and snapshot.enabled == 0
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("event", ["quiet", "start", "drift", "wait", "close", "interrupted"])
def test_watches_cover_both_snapshots_and_release_on_all_exits(tmp_path, monkeypatch, event):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    profile = ctx.home / "profile"
    ctx.controller_environment["CODEX_HOME"] = str(profile)
    roots = (profile, ctx.workspace, *probe.skill_roots(ctx))
    active = []
    opened = []
    calls: list[str] = []

    @contextmanager
    def hold(root, *, enumerate_directories):
        assert enumerate_directories == (root in roots[2:])
        opened.append(root)
        try:
            yield
        finally:
            assert opened.pop() == root

    def start(path, recursive, mask):
        assert path == str(opened[-1]) and recursive == (opened[-1] in roots[2:]) and mask == (31 if recursive else 3)
        if event == "start" and len(opened) == 2:
            return probe.w.HANDLE(-1).value
        active.append(len(opened))
        return active[-1]

    def wait(handle, timeout):
        assert timeout == 0 and handle in active and calls == ["read", "launch", "read"]
        if event == "drift" and handle == 2:
            return 0
        return 0xFFFFFFFF if event == "wait" else 258

    def close(handle):
        assert active.pop() == len(opened) == handle
        return event != "close" or handle != 2

    def require(ok):
        if not ok:
            raise OSError("notification failed")

    def function(library, name, args, restype):
        assert library == "kernel"
        return {
            "FindFirstChangeNotificationW": start,
            "WaitForSingleObject": wait,
            "FindCloseChangeNotification": close,
        }[name]

    frozen = probe.Inventory(("a",), "digest", 0)

    def discover(context, parent, names):
        assert tuple(opened) == roots and len(active) == len(roots) and names == frozen.names
        calls.append("read")
        return frozen

    monkeypatch.setattr(probe, "Native", lambda: SimpleNamespace(function=function))
    monkeypatch.setattr(probe, "WorkspaceReader", hold)
    monkeypatch.setattr(probe, "directory_entries", lambda *args, **kwargs: [])
    monkeypatch.setattr(probe, "require", require)
    monkeypatch.setattr(probe, "last_error", lambda: 5)
    monkeypatch.setattr(probe, "win_error", OSError)
    monkeypatch.setattr(probe, "discover", discover)
    expected = {"quiet": None, "interrupted": KeyboardInterrupt, "drift": probe.InstructionDirectoryChanged}.get(
        event, OSError
    )
    with pytest.raises(expected) if expected else nullcontext(), probe.guarded_inventory(ctx, tmp_path, frozen):
        calls.append("launch")
        if event == "interrupted":
            raise KeyboardInterrupt
    assert not active and not opened
    if event == "start":
        assert not calls
    elif event == "interrupted":
        assert calls == ["read", "launch"]
    else:
        assert calls == ["read", "launch", "read"]


def test_reject_external_skill_profile_before_observation(tmp_path):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    ctx.controller_environment["CODEX_HOME"] = str(tmp_path / "external")
    with pytest.raises(ValueError, match="anonymous"):
        probe.skill_roots(ctx)
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(sys.platform != "win32", reason="Native directory notifications")
@pytest.mark.parametrize("change", ["temporary", "replace", "same_size", "rename"])
def test_native_transient_writes_and_root_lifetime(tmp_path, change):
    root = tmp_path / "skill root Ω"
    path = probe.put_skill(root, "example", "ALPHA")
    before = path.read_bytes()
    with probe.unchanged_trees((root,)):
        assert path.read_bytes() == before
        with pytest.raises(OSError):
            root.rename(tmp_path / "moved")
    with pytest.raises(probe.InstructionDirectoryChanged), probe.unchanged_trees((root,)):
        if change == "temporary":
            transient = probe.put_skill(root, "temporary", "BETA")
            transient.unlink()
            transient.parent.rmdir()
        elif change == "replace":
            target = path.with_suffix(".tmp")
            target.write_bytes(before)
            target.replace(path)
        elif change == "same_size":
            for marker in (b"OMEGA", b"ALPHA"):
                with path.open("r+b") as skill_file:
                    skill_file.seek(before.index(b"ALPHA"))
                    skill_file.write(marker)
        else:
            renamed = path.parent.rename(root / "relocated")
            renamed.rename(path.parent)
    assert path.read_bytes() == before
    root.rename(tmp_path / "released")


@pytest.mark.parametrize("event", ["quiet", "different_prompt", "request_failed"])
def test_transient_control_requires_a_native_signal_and_cleans_up(tmp_path, monkeypatch, event):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    ctx.controller_environment["CODEX_HOME"] = str(ctx.home / "profile")
    roots = probe.skill_roots(ctx)
    frozen = probe.Inventory(("disabled",), "hash", 0)
    monkeypatch.setattr(probe, "guarded_inventory", lambda *args: nullcontext())

    def capture(*args):
        assert (roots[0] / probe.TRANSIENT / "SKILL.md").is_file()
        if event == "request_failed":
            raise ValueError("request failed")
        return json.dumps(message(probe.PROMPT)).encode()

    monkeypatch.setattr(probe, "capture_prompt", capture)
    baseline = probe.comparable(json.dumps(message(probe.PROMPT)).encode(), ctx.home / "profile", probe.PROMPT, set())
    expected = {
        "quiet": "escaped detection",
        "different_prompt": "changed the request",
        "request_failed": "request failed",
    }
    with pytest.raises(ValueError, match=expected[event]):
        probe.exercise_transient(ctx, tmp_path, frozen, "" if event == "different_prompt" else baseline, set())
    assert not list(roots[0].iterdir())


def test_state_directory_is_distinct_from_instruction_profile(tmp_path):
    ctx = TrialContext(tmp_path / "owner Ω", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    flag, option = rpc.skill_control_options(ctx, ())
    assert flag == "-c" and tomllib.loads(option) == {"sqlite_home": str(ctx.home / "sqlite")}
    assert rpc.skill_control_options(ctx, ("example",)) == [flag, option, *rpc.disabled_skills(("example",))]


@pytest.mark.parametrize("filename", ["AGENTS.override.md", "AGENTS.md"])
@pytest.mark.parametrize("scope", ["global", "project"])
def test_unexpected_file_stops_discovery_and_stays_intact(tmp_path, monkeypatch, filename, scope):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    profile = ctx.home / "profile"
    ctx.controller_environment["CODEX_HOME"] = str(profile)
    profile.mkdir(parents=True)
    ctx.workspace.mkdir()
    file = (profile if scope == "global" else ctx.workspace) / filename
    file.write_bytes(b"untouched")
    monkeypatch.setattr(probe, "unchanged_trees", lambda *args, **kwargs: nullcontext())
    monkeypatch.setattr(probe, "discover", lambda *args: pytest.fail("unexpected discovery"))
    with pytest.raises(probe.InventoryChanged, match=f"{scope} instructions"):
        probe.request(ctx, tmp_path / "attempt", probe.Inventory((), "empty", 0), probe.PROMPT, set())
    assert file.read_bytes() == b"untouched"


@pytest.mark.parametrize("mode", ["global", "project", "suppressed"])
@pytest.mark.parametrize("event", ["success", "wrong_content", "missing_signal", "wrong_root", "early", "failed"])
def test_instruction_controls_check_both_activation_and_detection(tmp_path, monkeypatch, mode, event):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    profile = ctx.home / "profile"
    ctx.controller_environment["CODEX_HOME"] = str(profile)
    profile.mkdir(parents=True)
    ctx.workspace.mkdir()
    root = profile if mode == "global" else ctx.workspace
    captures = []

    @contextmanager
    def guard(*args):
        if event == "early":
            raise probe.InstructionDirectoryChanged(root)
        yield
        assert not list(root.iterdir())
        if event != "missing_signal":
            raise probe.InstructionDirectoryChanged(ctx.workspace / ".agents" if event == "wrong_root" else root)

    monkeypatch.setattr(probe, "guarded_inventory", guard)

    def capture(*args, enable_project_docs):
        assert enable_project_docs == (mode == "project")
        (path,) = root.iterdir()
        captures.append(path.name)
        if event == "failed":
            raise RuntimeError("capture failed")
        body = message(probe.PROMPT)
        if (mode != "suppressed") != (event == "wrong_content"):
            body["instructions"] = path.read_text(encoding="utf-8")
        return json.dumps(body).encode()

    monkeypatch.setattr(probe, "capture_prompt", capture)
    baseline = probe.comparable(json.dumps(message(probe.PROMPT)).encode(), profile, probe.PROMPT, set())
    expected = {
        "wrong_content": "changed the request" if mode == "suppressed" else "did not activate",
        "missing_signal": "escaped detection",
        "wrong_root": "instruction directory changed",
        "early": "instruction directory changed",
        "failed": "capture failed",
    }
    error = RuntimeError if event == "failed" else ValueError
    with pytest.raises(error, match=expected[event]) if event != "success" else nullcontext():
        rejected = probe.exercise_instructions(ctx, tmp_path, probe.Inventory((), "empty", 0), set(), mode, baseline)
        assert captures == rejected == ["AGENTS.md", "AGENTS.override.md"]
    assert not list(profile.iterdir()) and not list(ctx.workspace.iterdir())


def test_catalog_separates_external_namesakes_and_matches_whole_components(tmp_path):
    project = tmp_path / "workspace"
    root = project / ".codex"
    skills = [
        skill(root / "skills", scope="repo"),
        skill(project / ".codex-old/skills", scope="repo"),
        skill(tmp_path / "shared"),
    ]
    listing = probe.inventory(result(project, skills), project, roots=(root,))
    assert listing.names == ("example",)
    assert (
        listing.owned == (probe.Fixture(0, "skills/example/SKILL.md", "example", "repo"),) and len(listing.outside) == 2
    )
    assert listing.outside_counts() == {"repo": 1, "user": 1}
    assert "shared" not in repr(listing)
    with pytest.raises(probe.InventoryChanged):
        listing.require_disabled(probe.inventory(result(project, skills), project, roots=(project,)))
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(sys.platform != "win32", reason="Native read sharing and notifications")
@pytest.mark.parametrize("event", ["before", "during", "late", "exception"])
def test_guard_pins_entries_and_observes_project_layer(tmp_path, monkeypatch, event):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    ctx.controller_environment["CODEX_HOME"] = str(ctx.home / "profile")
    roots = probe.skill_roots(ctx)
    assert ctx.workspace / ".codex" in roots
    for root in roots:
        root.mkdir(parents=True)
    file = probe.put_skill(ctx.workspace / ".codex/skills", "fixture", "unchanged")
    outside = skill(tmp_path / "unavailable")
    rows = [skill(file.parent.parent, "fixture", scope="repo"), outside]
    frozen = probe.inventory(result(ctx.workspace, rows), ctx.workspace, roots=roots)
    assert len(frozen.owned) == len(frozen.outside) == 1
    calls: list[str] = []

    def reload_inventory(*args):
        if calls:
            with pytest.raises(PermissionError), file.open("r+b"):
                pytest.fail("File released before the second discovery finished")
        calls.append("reload")
        return frozen

    monkeypatch.setattr(probe, "discover", reload_inventory)
    if event == "before":
        with (
            file.open("r+b"),
            pytest.raises(ValueError, match="NTSTATUS"),
            probe.guarded_inventory(ctx, tmp_path, frozen),
        ):
            pytest.fail("An outstanding writer must prevent launch")
    else:
        expected = {"late": probe.InstructionDirectoryChanged, "exception": RuntimeError}.get(event)
        with pytest.raises(expected) if expected else nullcontext(), probe.guarded_inventory(ctx, tmp_path, frozen):
            assert b"unchanged" in file.read_bytes()
            with pytest.raises(PermissionError), file.open("r+b"):
                pytest.fail("File must stay read-only during the request")
            if event == "late":
                extra = probe.put_skill(file.parent.parent, "temporary", "temporary")
                extra.unlink()
                extra.parent.rmdir()
            if event == "exception":
                raise RuntimeError("interrupted")
    assert len(calls) == {"before": 0, "exception": 1}.get(event, 2)
    file.write_bytes(b"released")
    assert file.read_bytes() == b"released"


def test_only_declared_fixtures_may_change_between_replays(tmp_path):
    root = tmp_path / "workspace/.codex"
    expected = frozenset({probe.Fixture(0, "skills/added/SKILL.md", "added", "repo")})
    shared = skill(tmp_path / "shared", enabled=True)
    owned = skill(root / "skills", "added", scope="repo", enabled=True)

    def capture(*items):
        return probe.inventory(result(tmp_path, list(items)), tmp_path, roots=(root,))

    original = capture(shared)
    original.require_fixtures(capture(owned, shared), expected)
    for items in (
        [owned, dict(shared, description="changed")],
        [owned, skill(tmp_path / "elsewhere", enabled=True)],
        [shared, dict(owned, enabled=False)],
        [shared, dict(owned, name="unknown")],
        [shared, dict(owned, path=str(tmp_path / "elsewhere/SKILL.md"))],
        [shared, owned, skill(root / "additional")],
    ):
        with pytest.raises(probe.InventoryChanged):
            original.require_fixtures(capture(*items), expected)


@pytest.mark.parametrize("swap_fixture", [False, True])
def test_fixture_admission_detects_activation_swaps_even_with_matching_totals(tmp_path, swap_fixture):
    root = tmp_path / "workspace/.codex"
    expected = frozenset({probe.Fixture(0, "skills/added/SKILL.md", "added", "repo")})

    def capture(*items):
        return probe.inventory(result(tmp_path, list(items)), tmp_path, roots=(root,))

    first = skill(tmp_path / "shared-a", enabled=True)
    second = skill(tmp_path / "shared-b")
    fixture = skill(root / "skills", "added", scope="repo", enabled=True)
    original = capture(first, second)
    frozen = capture(second, fixture, first)
    original.require_fixtures(frozen, expected)
    assert frozen.outside_counts() == {"user": 2, "repo": 0}
    assert len(frozen.outside_enabled) == 1
    changed = capture(
        dict(first, enabled=swap_fixture),
        dict(second, enabled=True),
        dict(fixture, enabled=not swap_fixture),
    )
    assert changed.enabled == frozen.enabled
    assert changed.fingerprint == frozen.fingerprint
    with pytest.raises(probe.InventoryChanged):
        original.require_fixtures(changed, expected)
    frozen.require_disabled(capture(dict(first, enabled=False), second, dict(fixture, enabled=False)))
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(sys.platform != "win32", reason="Native file sharing")
@pytest.mark.parametrize("index", range(4))
@pytest.mark.parametrize("before", [False, True])
def test_pin_unlisted_references_before_discovery(tmp_path, monkeypatch, index, before):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    ctx.controller_environment["CODEX_HOME"] = str(ctx.home / "profile")
    roots = probe.skill_roots(ctx)
    for root in roots:
        root.mkdir(parents=True)
    file = roots[index] / "demo" / "references" / "guide Ω.md"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"untouched")
    # Discovery reports no skills. Even a supporting file absent from the listing must be stable.
    frozen = probe.Inventory((), "empty", 0)
    calls = []

    def verify():
        assert file.read_bytes() == b"untouched"
        with pytest.raises(PermissionError), file.open("r+b"):
            pytest.fail("A concurrent writer opened a reference file")

    def snapshot(*args):
        verify()
        calls.append("discovery")
        return frozen

    monkeypatch.setattr(probe, "discover", snapshot)
    if before:
        with (
            file.open("r+b"),
            pytest.raises(ValueError, match="NTSTATUS 0xc0000043"),
            probe.guarded_inventory(ctx, tmp_path, frozen),
        ):
            pytest.fail("An outstanding writer must prevent discovery")
        assert not calls
    else:
        with probe.guarded_inventory(ctx, tmp_path, frozen):
            verify()
            calls.append("request")
        assert calls == ["discovery", "request", "discovery"]
    file.write_bytes(b"released")
    assert file.read_bytes() == b"released"


@pytest.mark.parametrize("failure", ["names", "reparse", "size", "depth", "budget"])
def test_reference_inventory_fails_closed(tmp_path, monkeypatch, failure):
    def entry(name, attrs=0):
        return SimpleNamespace(name=name, attributes=attrs, size=1)

    def entries(reader, directory, *, max_entries, max_name_bytes):
        if failure == "names":
            return [entry("X"), entry("x")]
        if failure == "reparse":
            return [entry("alias", 0x400)]
        if failure == "size":
            return [entry("changed")]
        if failure == "depth":
            return [entry("nested", 0x10)]
        if max_entries == 0:
            raise ValueError("directory entry count exceeds the admitted object limit")
        return [entry(str(i)) for i in range(max_entries)]

    monkeypatch.setattr(probe, "directory_entries", entries)
    reader = probe.WorkspaceReader(tmp_path, enumerate_directories=True)
    monkeypatch.setattr(reader, "open_file_metadata", lambda name: (None, None, 2 if failure == "size" else 1))
    with pytest.raises(ValueError, match="Ambiguous|changed before|path budget|entry count"):
        probe.pin_fixture_resources([reader, reader])


def test_newly_listed_entrypoint_must_have_been_held_before_discovery(tmp_path, monkeypatch):
    context = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    context.controller_environment["CODEX_HOME"] = str(context.home / "profile")
    monkeypatch.setattr(probe, "unchanged_trees", lambda roots, **kwargs: nullcontext([]))
    frozen = probe.Inventory(("new",), "same", 0, (probe.Fixture(2, "skills/new/SKILL.md", "new", "repo"),))
    monkeypatch.setattr(probe, "discover", lambda *args: frozen)
    with (
        pytest.raises(probe.InventoryChanged, match="outside the held"),
        probe.guarded_inventory(context, tmp_path, frozen),
    ):
        pytest.fail("A matching listing cannot replace a held entrypoint")


def test_fixture_budget_counts_utf8_paths_across_roots(tmp_path, monkeypatch):
    # The repeated parent is cheap to enumerate but expensive to retain in every path.
    folder = "Ω" * 250
    sizes = []

    def entries(reader, directory, *, max_entries, max_name_bytes):
        sizes.append(max_name_bytes)
        if not directory or directory.count("/") < 2:
            return [SimpleNamespace(name=folder, attributes=0x10, size=0)]
        return [SimpleNamespace(name=f"{n}.txt", attributes=0, size=0) for n in range(400)]

    monkeypatch.setattr(probe, "directory_entries", entries)
    reader = probe.WorkspaceReader(tmp_path, enumerate_directories=True)
    monkeypatch.setattr(reader, "open_file_metadata", lambda name: (None, None, 0))
    with pytest.raises(ValueError, match="path budget"):
        probe.pin_fixture_resources([reader, reader])
    assert len(sizes) == 8
    assert sizes[0] == 1024 * 1024
    assert sizes[1] == sizes[0] - len(folder.encode("utf-8"))
    assert sizes[4] < sizes[0] // 2


@pytest.mark.parametrize("change", ["scope", "names", "location", "root"])
def test_fixture_identity_is_bound_to_the_declared_source(tmp_path, change):
    roots = (tmp_path / "first", tmp_path / "second")
    first = skill(roots[0], "one", enabled=True)
    second = skill(roots[1], "two", enabled=True)
    expected = frozenset(
        {
            probe.Fixture(0, "one/SKILL.md", "one", "user"),
            probe.Fixture(1, "two/SKILL.md", "two", "user"),
        }
    )

    def snapshot(*items):
        return probe.inventory(result(tmp_path, list(items)), tmp_path, roots=roots)

    original = snapshot()
    original.require_fixtures(snapshot(second, first), expected)
    if change == "scope":
        first["scope"] = "repo"
    elif change == "names":
        first["name"], second["name"] = second["name"], first["name"]
    elif change == "location":
        first["path"] = str(roots[0] / "other/SKILL.md")
    else:
        first["path"] = str(roots[1] / "one/SKILL.md")
    with pytest.raises(probe.InventoryChanged):
        original.require_fixtures(snapshot(first, second), expected)


def test_strict_request_mode_cannot_be_combined_with_discovery_only(tmp_path):
    with pytest.raises(ValueError, match="discovery alone"):
        probe.qualify(tmp_path, discovery_only=True, require_empty=True)
    with pytest.raises(SystemExit) as exc:
        probe.main(["--qualification", str(tmp_path), "--require-empty", "--check-discovery"])
    assert exc.value.code == 2


@pytest.mark.parametrize("flag", ["--check-discovery", "--require-empty"])
def test_suppression_diagnostic_conflicts_with_empty_discovery(flag, tmp_path):
    with pytest.raises(SystemExit) as exc:
        probe.main(["--qualification", str(tmp_path), "--diagnose-suppression", flag])
    assert exc.value.code == 2


def test_suppression_diagnostic_cannot_claim_a_clean_baseline(tmp_path, monkeypatch, capsys):
    def diagnostic(qualification, *, discovery_only, require_empty):
        assert not discovery_only and not require_empty
        return {"ok": True, "initial_discovery_empty": False}

    monkeypatch.setattr(probe, "qualify", diagnostic)
    assert probe.main(["--qualification", str(tmp_path), "--diagnose-suppression"]) == 0
    assert "Suppression diagnostic passed" in capsys.readouterr().out


def test_suppression_error_keeps_private_paths_out_of_reports(tmp_path, monkeypatch, capsys):
    def failure(*args, **kwargs):
        raise OSError("private-profile")

    monkeypatch.setattr(probe, "qualify", failure)
    assert probe.main(["--qualification", str(tmp_path), "--diagnose-suppression", "--json"]) == 1
    output = capsys.readouterr().out
    assert "private-profile" not in output
    assert json.loads(output)["error"] == "OSError"


@pytest.mark.parametrize("case", ["empty", "enabled", "disabled", "missed", "drift", "error", "collision"])
@pytest.mark.parametrize("mode", [[], ["--check-discovery"], ["--require-empty"], ["--preflight"]])
def test_discovery_checks_three_native_listings_before_requests(tmp_path, monkeypatch, capsys, case, mode):
    early = "--preflight" in mode
    strict = not early and "--check-discovery" not in mode
    private = "private-external-skill"
    qualification = {k: str(tmp_path) for k in ("cli", "python", "git")}
    qualification["cli_sha256"] = "a" * 64
    (tmp_path / "qualification.json").write_text(json.dumps(qualification), encoding="utf-8")
    monkeypatch.setattr(probe, "check", lambda *_: {"ok": True})
    monkeypatch.setattr(probe, "initialize_fixture", lambda *_: None)
    monkeypatch.setattr(probe, "capture_prompt", lambda *_: pytest.fail("Prompt sent during discovery"))
    calls = []

    def make_context(home, workspace, cli, python, roots):
        (home / "profile").mkdir(parents=True)
        return TrialContext(home, workspace, cli, python, roots, {"CODEX_HOME": str(home / "profile")}, {})

    def reload_catalog(ctx, destination, model, effort, names):
        assert names == ()
        calls.append(destination)
        if case == "error":
            raise ValueError(private)
        rows = []
        if case in {"enabled", "disabled"} or (case == "drift" and len(calls) == 3):
            rows.append(skill(tmp_path, private, enabled=case == "enabled"))
        if case == "collision":
            rows.append(skill(tmp_path, probe.USER))
        for folder, scope in (
            (ctx.home / "profile/skills", "user"),
            (ctx.workspace / ".agents/skills", "repo"),
            (ctx.workspace / ".codex/skills", "repo"),
        ):
            for file in folder.glob("*/SKILL.md"):
                if case != "missed":
                    description = file.read_text(encoding="utf-8").splitlines()[2].removeprefix("description: ")
                    rows.append(skill(folder, file.parent.name, scope=scope, enabled=True, description=description))
        return result(ctx.workspace, rows)

    monkeypatch.setattr(probe, "create_context", make_context)
    monkeypatch.setattr(probe, "skill_inventory_control", reload_catalog)

    def requests(ctx, scratch, original):
        assert strict and case == "empty" and len(calls) == 3
        assert not original.outside and not original.owned
        assert ctx.workspace.parent == scratch
        assert all(not list(root.rglob("SKILL.md")) for root in probe.skill_roots(ctx))
        return {"mode": "requests", "ok": True}

    monkeypatch.setattr(probe, "exercise_requests", requests)
    if early:
        fake = tmp_path / "fake"
        fake.write_bytes(b"fixture")
        monkeypatch.setattr(probe, "_pinned_cli_digest", lambda: probe.digest(fake))
        monkeypatch.setattr(probe, "check", lambda *_: pytest.fail("Preflight needs no context record"))
        code = probe.main(["--preflight", str(fake), str(fake), str(fake), "--json"])
    else:
        code = probe.main(["--qualification", str(tmp_path), *mode, "--json"])
    output = capsys.readouterr().out
    assert private not in output and str(tmp_path.name) not in output
    report = json.loads(output)
    assert report["complete_trial_boundary_qualified"] is False
    assert report["model_inferences"] == 0
    assert report["ok"] is (case == "empty")
    assert len(calls) == {"missed": 2, "error": 1, "collision": 1}.get(case, 3)
    assert all(not destination.parent.parent.exists() for destination in calls)
    if case in {"empty", "enabled", "disabled"}:
        assert code == (0 if case == "empty" else 3)
        assert report["empty_discovery_required"] is True
        assert report["initial_discovery_empty"] is (case == "empty")
        if early:
            assert report["mode"] == "preflight"
            assert report["prompt_requests"] == 0
            assert "context_sha256" not in report and "matched_requests" not in report
        elif strict and case == "empty":
            assert report["mode"] == "requests"
            assert report["observed_fixture_entrypoints"] == 3 and "prompt_requests" not in report
        else:
            assert report["mode"] == "discovery"
            assert report["observed_fixture_entrypoints"] == 3 and report["prompt_requests"] == 0
        assert report["discovered_outside_watched_trees"] == int(case != "empty")
        assert report["outside_enabled_before_controls"] == int(case == "enabled")
    else:
        assert code == 1 and "error" in report


@pytest.mark.skipif(sys.platform != "win32", reason="Native read sharing and notifications")
@pytest.mark.parametrize("event", ["quiet", "changed", "override", "transient", "writer", "global"])
def test_package_instruction_is_pinned_without_admitting_extra_instructions(tmp_path, monkeypatch, event):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    profile = ctx.home / "profile"
    ctx.controller_environment["CODEX_HOME"] = str(profile)
    for root in probe.skill_roots(ctx):
        root.mkdir(parents=True)
    file = ctx.workspace / "AGENTS.md"
    file.write_bytes(b"edited" if event == "changed" else b"original")
    digest = hashlib.sha256(b"original").hexdigest()
    override = ctx.workspace / "AGENTS.override.md"
    if event == "override":
        override.write_bytes(b"override")
    if event == "global":
        (profile / "AGENTS.md").write_bytes(b"original")
    frozen = probe.Inventory((), "empty", 0)
    calls = []

    def observe(*args):
        with pytest.raises(PermissionError), file.open("r+b"):
            pytest.fail("Instructions were writable during discovery")
        calls.append("discovery")
        return frozen

    monkeypatch.setattr(probe, "discover", observe)
    error = {"quiet": None, "writer": ValueError, "transient": probe.InstructionDirectoryChanged}.get(
        event, probe.InventoryChanged
    )
    with (
        file.open("r+b") if event == "writer" else nullcontext(),
        pytest.raises(error) if error else nullcontext(),
        probe.guarded_inventory(ctx, tmp_path, frozen, package_sha256=digest),
    ):
        calls.append("capture")
        if event == "transient":
            override.write_bytes(b"transient")
            override.unlink()
    assert calls == (["discovery", "capture", "discovery"] if event in {"quiet", "transient"} else [])
    file.write_bytes(b"released")


def test_drift_has_a_specific_path_free_diagnostic(tmp_path, monkeypatch, capsys):
    private = "private-user-name"
    record = {"source_sha256": {private: "a" * 64}}
    (tmp_path / "qualification.json").write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(probe, "check", lambda *_: {"ok": False, "errors": [private]})
    monkeypatch.setattr(probe, "initialize_fixture", lambda *_: pytest.fail("stale record used"))
    assert probe.main(["--qualification", str(tmp_path), "--check-discovery", "--json"]) == 1
    output = capsys.readouterr().out
    assert private not in output and tmp_path.name not in output
    assert json.loads(output)["error"] == "ContextSourcesChanged"


@pytest.mark.parametrize(
    ("present", "issues"),
    [
        ([], []),
        (["AGENTS.md"], ["global_instructions_present"]),
        (["AGENTS.override.md"], ["global_instructions_present"]),
        (["rules/local.rules"], ["global_rules_present"]),
        (["skills/extra/SKILL.md"], ["skills_directory_not_empty"]),
        (["skills/notes.txt"], ["skills_directory_not_empty"]),
        (
            ["AGENTS.override.md", "rules/user.rules", "skills/private/SKILL.md"],
            ["global_instructions_present", "global_rules_present", "skills_directory_not_empty"],
        ),
    ],
)
@pytest.mark.parametrize("outside", [False, True])
def test_signin_home_diagnostic_is_separate_from_anonymous_discovery(
    tmp_path, monkeypatch, capsys, present, issues, outside
):
    home = tmp_path / "private-home"
    (home / "skills").mkdir(parents=True)
    for entry in [*present, "rules/notes.txt"]:
        path = home / entry
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("private-body", encoding="utf-8")
    original = {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}
    calls = []

    def discovery(qualification, *, discovery_only, require_empty):
        assert not require_empty
        calls.append((qualification, discovery_only))
        return {
            "ok": not outside,
            "initial_discovery_empty": not outside,
            "model_inferences": 0,
            "prompt_requests": 0,
            "complete_trial_boundary_qualified": False,
        }

    monkeypatch.setattr(probe, "qualify", discovery)
    args = ["--qualification", str(tmp_path), "--check-discovery", "--signin-home", str(home), "--json"]
    with monkeypatch.context() as scoped:
        scoped.setattr(type(home), "open", lambda *_a, **_kw: pytest.fail("unexpected content read"))
        status = probe.main(args)
    output = capsys.readouterr().out
    assert calls == [(tmp_path.resolve(), True)]
    assert "private" not in output and tmp_path.name not in output
    report = json.loads(output)
    assert report["signin_home_observations"] == issues
    assert report["initial_discovery_empty"] is not outside
    assert report["ok"] is (not outside and not issues)
    assert status == (3 if outside or issues else 0)
    assert {p: p.read_bytes() for p in home.rglob("*") if p.is_file()} == original


@pytest.mark.parametrize("case", ["missing", "relative", "file", "skills_file", "changed"])
def test_profile_observation_errors_cannot_pass_as_empty(tmp_path, monkeypatch, capsys, case):
    home = tmp_path / "private-home"
    if case == "relative":
        home = type(home)("private-home")
    elif case == "file":
        home.touch()
    elif case in {"changed", "skills_file"}:
        home.mkdir()
        if case == "skills_file":
            (home / "skills").touch()

    def discovery(*_args, **_kwargs):
        if case == "changed":
            (home / "AGENTS.md").touch()
        return {"ok": True, "initial_discovery_empty": True}

    monkeypatch.setattr(probe, "qualify", discovery)
    args = ["--qualification", str(tmp_path), "--check-discovery", "--signin-home", str(home), "--json"]
    assert probe.main(args) == 1
    output = capsys.readouterr().out
    assert "private" not in output and tmp_path.name not in output
    assert json.loads(output)["ok"] is False


def test_profile_diagnostic_never_starts_request_controls(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(probe, "qualify", lambda *_a, **_kw: pytest.fail("unexpected request"))
    with pytest.raises(SystemExit) as error:
        probe.main(["--qualification", str(tmp_path), "--signin-home", str(tmp_path)])
    assert error.value.code == 2
    assert "--signin-home requires --check-discovery" in capsys.readouterr().err


def test_active_fixture_tracks_identity_even_when_counts_and_catalog_match(tmp_path):
    roots = (tmp_path / "left", tmp_path / "right")
    entries = [skill(root, scope="repo") for root in roots]

    def snapshot(index):
        rows = [dict(entry, enabled=i == index) for i, entry in enumerate(entries)]
        return probe.inventory(result(tmp_path, rows), tmp_path, roots=roots)

    left, right = snapshot(0), snapshot(1)
    assert left.fingerprint == right.fingerprint
    assert left.enabled == right.enabled == 1
    assert left.owned == right.owned
    assert left.owned_enabled == {left.owned[0]}
    assert right.owned_enabled == {right.owned[1]}
    assert not snapshot(None).owned_enabled


@pytest.mark.parametrize(
    ("event", "diagnostic"),
    [
        ("ok", None),
        ("limit", "reached the active process limit"),
        ("monitor", "monitoring failed"),
        ("lost", "missing or malformed"),
        ("wrong", "Unexpected skill capture process limit"),
        ("load", "skill load failure"),
    ],
)
def test_prompt_rejects_incomplete_native_discovery(tmp_path, monkeypatch, event, diagnostic):
    import qualify_trial_context as native

    ctx = TrialContext(tmp_path / "home", tmp_path / "work", tmp_path / "client", tmp_path / "py", (), {}, {})

    @contextmanager
    def peer(model):
        yield SimpleNamespace(endpoint="scripted", rejected=0, request=b"observed")

    def execute(argv, **options):
        assert options["process_limit"] == 120
        assert options["monitor_active_process_limit"] is True
        assert options["timeout"] == 40
        assert options["memory_limit"] == 2 * 1024**3
        assert options["output_limit"] == 8 * 1024**2
        if event == "load":
            options["stderr"].write(b"ERROR failed to load skill private-name: private details\n")
        else:
            options["stderr"].write(b"WARN unrelated message\n")
        result: dict[str, object] = {**CLEAN, "active_process_limit": 32 if event == "wrong" else 120}
        if event != "lost":
            result["active_process_limit_observation"] = {
                "notification_observed": event == "limit",
                "error": 5 if event == "monitor" else None,
            }
        if event in ("limit", "monitor"):
            result["termination_reason"] = (
                "active_process_limit" if event == "limit" else "process_limit_observation_error"
            )
            result["exit_code"] = 124
        return result

    monkeypatch.setattr(native, "run_owned", execute)
    monkeypatch.setattr(probe, "prompt_peer", peer)
    monkeypatch.setattr(probe, "command", lambda *a, **kw: ["cli", "exec", "-"])
    output = tmp_path / "arbitrary"
    if diagnostic is None:
        assert probe.capture_prompt(ctx, output, (), "prompt") == b"observed"
    else:
        with pytest.raises(ValueError, match=diagnostic) as failure:
            probe.capture_prompt(ctx, output, (), "prompt")
        assert "private" not in str(failure.value)


def test_ordinary_capture_keeps_existing_limits(tmp_path, monkeypatch):
    import qualify_trial_context as native

    ctx = TrialContext(tmp_path / "home", tmp_path / "work", tmp_path / "client", tmp_path / "py", (), {}, {})

    def execute(argv, **options):
        assert options["process_limit"] == 32
        assert options["monitor_active_process_limit"] is False
        return CLEAN

    monkeypatch.setattr(native, "run_owned", execute)
    assert native.capture(ctx, ["cli"], tmp_path / "capture") == CLEAN


@pytest.mark.parametrize("change", ["none", "missing", "swapped", "stale"])
def test_discovery_checks_each_fixture_description(tmp_path, monkeypatch, change):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    ctx.controller_environment["CODEX_HOME"] = str(ctx.home / "profile")
    roots = probe.skill_roots(ctx)
    for root in roots:
        root.mkdir(parents=True)
    original = probe.inventory(result(ctx.workspace, []), ctx.workspace, roots=roots)

    def reload(*_):
        rows = []
        for fixture in sorted(probe.FIXTURES):
            path = roots[fixture.root] / fixture.path
            description = path.read_text(encoding="utf-8").splitlines()[2].removeprefix("description: ")
            rows.append(
                skill(path.parent.parent, fixture.name, scope=fixture.scope, enabled=True, description=description)
            )
        if change == "missing":
            del rows[0]["description"]
        elif change == "swapped":
            rows[0]["description"], rows[1]["description"] = rows[1]["description"], rows[0]["description"]
        elif change == "stale":
            rows[0]["description"] = "Unrelated guide."
        return result(ctx.workspace, list(reversed(rows)))

    monkeypatch.setattr(probe, "skill_inventory_control", reload)
    with pytest.raises(probe.InventoryChanged, match="description") if change != "none" else nullcontext():
        probe.install_fixtures(ctx, tmp_path, original)


@pytest.mark.parametrize(
    "extra",
    [
        ["--qualification", "missing"],
        ["--check-discovery"],
        ["--require-empty"],
        ["--diagnose-suppression"],
        ["--signin-home", "unused"],
    ],
)
def test_preflight_cannot_claim_qualification_or_open_signin(extra):
    with pytest.raises(SystemExit) as exc:
        probe.main(["--preflight", "cli", "python", "git", *extra])
    assert exc.value.code == 2


def test_preflight_stops_before_launch_on_unpinned_client(tmp_path, monkeypatch, capsys):
    fake = tmp_path / "fake"
    fake.write_bytes(b"fixture")
    monkeypatch.setattr(probe, "initialize_fixture", lambda *_: pytest.fail("Unexpected launch"))
    assert probe.main(["--preflight", str(fake), str(fake), str(fake), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "ValueError"


def test_preflight_rejects_runtime_replacement_after_discovery(tmp_path, monkeypatch):
    cli, python, git = (tmp_path / name for name in ("cli", "python", "git"))
    for path in (cli, python, git):
        path.write_bytes(b"fixture")
    monkeypatch.setattr(probe, "_pinned_cli_digest", lambda: probe.digest(cli))

    def replacement(*args, **kwargs):
        git.write_bytes(b"changed")
        return {"ok": True}

    monkeypatch.setattr(probe, "_run_inventory", replacement)
    with pytest.raises(ValueError, match="runtime changed"):
        probe._preflight(cli, python, git)


@pytest.mark.parametrize("failure", ["none", "stale-listing", "stale-request"])
def test_final_request_uses_restored_inventory(tmp_path, monkeypatch, failure):
    context = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    original = probe.Inventory((), "empty", 0)
    files = tuple(probe.put_skill(tmp_path / str(i), f"test-{i}", "fixture") for i in range(4))
    calls = []

    def reload(ctx, parent):
        assert ctx is context and parent == tmp_path
        assert all(not path.parent.exists() for path in files)
        calls.append("listing")
        return probe.Inventory((), "different", 0) if failure == "stale-listing" else original

    seen: probe.RequestIds = set()

    def replay(ctx, dest, inventory, prompt, ids):
        assert ctx is context and dest == tmp_path / "restored"
        assert inventory is original and prompt == probe.PROMPT and ids is seen
        calls.append("request")
        return "unexpected" if failure == "stale-request" else "baseline"

    monkeypatch.setattr(probe, "discover", reload)
    monkeypatch.setattr(probe, "request", replay)
    if failure == "none":
        probe.restore_baseline(context, tmp_path, original, files, "baseline", seen)
    else:
        with pytest.raises(probe.InventoryChanged):
            probe.restore_baseline(context, tmp_path, original, files, "baseline", seen)
    assert calls == (["listing"] if failure == "stale-listing" else ["listing", "request"])
