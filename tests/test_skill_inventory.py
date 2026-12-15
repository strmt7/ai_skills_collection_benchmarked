from __future__ import annotations

import json
import sys
import tomllib
from contextlib import contextmanager, nullcontext
from types import SimpleNamespace
from uuid import uuid4

import _trial_rpc as rpc
import pytest
import qualify_skill_inventory as probe
from _trial_context import TrialContext

from tests.native_request import message

CLEAN = {"exit_code": 0, "job_active_processes_after_cleanup": 0}


def result(root, skills):
    row = {"cwd": str(root), "errors": [], "skills": skills}
    return {
        "initialize": {"id": 1, "result": {}},
        "inventory": {"id": 2, "result": {"data": [row]}},
        "worker_stopped": True,
        "process": CLEAN.copy(),
    }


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


def test_comparison_checks_final_message_and_preserves_every_other_setting(tmp_path):
    def compare(body, prompt=probe.PROMPT):
        return probe.comparable(json.dumps(body).encode(), tmp_path, prompt)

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

    def capture(context, argv, out):
        launched.append(argv)
        return CLEAN

    monkeypatch.setattr(probe, "capture", capture)
    monkeypatch.setattr(probe, "discover", lambda *a: next(results))
    with pytest.raises(probe.InventoryChanged):
        probe.request(ctx, tmp_path / "capture", original, "prompt")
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
        streams["stdout"].write(b'{"id":1,"result":{}}\n')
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
    roots = (profile, profile / "skills", profile / ".agents", ctx.workspace / ".agents", ctx.workspace / ".codex")
    active = []
    opened = []
    calls: list[str] = []

    @contextmanager
    def hold(root, *, enumerate_directories):
        assert enumerate_directories == (root != profile)
        opened.append(root)
        try:
            yield
        finally:
            assert opened.pop() == root

    def start(path, recursive, mask):
        assert path == str(opened[-1]) and recursive == (opened[-1] != profile) and mask == (31 if recursive else 3)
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
    baseline = probe.comparable(json.dumps(message(probe.PROMPT)).encode(), ctx.home / "profile", probe.PROMPT)
    expected = {
        "quiet": "escaped detection",
        "different_prompt": "changed the request",
        "request_failed": "request failed",
    }
    with pytest.raises(ValueError, match=expected[event]):
        probe.exercise_transient(ctx, tmp_path, frozen, "" if event == "different_prompt" else baseline)
    assert not list(roots[0].iterdir())


def test_state_directory_is_distinct_from_instruction_profile(tmp_path):
    ctx = TrialContext(tmp_path / "owner Ω", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    flag, option = rpc.skill_control_options(ctx, ())
    assert flag == "-c" and tomllib.loads(option) == {"sqlite_home": str(ctx.home / "sqlite")}
    assert rpc.skill_control_options(ctx, ("example",)) == [flag, option, *rpc.disabled_skills(("example",))]


@pytest.mark.parametrize("filename", ["AGENTS.override.md", "AGENTS.md"])
def test_unexpected_global_file_stops_discovery_and_stays_intact(tmp_path, monkeypatch, filename):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    profile = ctx.home / "profile"
    ctx.controller_environment["CODEX_HOME"] = str(profile)
    profile.mkdir(parents=True)
    file = profile / filename
    file.write_bytes(b"untouched")
    monkeypatch.setattr(probe, "unchanged_trees", lambda *args, **kwargs: nullcontext())
    monkeypatch.setattr(probe, "discover", lambda *args: pytest.fail("unexpected discovery"))
    with pytest.raises(probe.InventoryChanged, match="global instructions"):
        probe.request(ctx, tmp_path / "attempt", probe.Inventory((), "empty", 0), probe.PROMPT)
    assert file.read_bytes() == b"untouched"


@pytest.mark.parametrize("event", ["missing_marker", "missing_signal", "wrong_root"])
def test_global_control_requires_both_activation_and_detection(tmp_path, monkeypatch, event):
    ctx = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})
    profile = ctx.home / "profile"
    ctx.controller_environment["CODEX_HOME"] = str(profile)
    profile.mkdir(parents=True)

    @contextmanager
    def guard(*args):
        yield
        if event == "wrong_root":
            raise probe.InstructionDirectoryChanged(ctx.workspace / ".agents")

    monkeypatch.setattr(probe, "guarded_inventory", guard)

    def capture(*args):
        body = message(probe.PROMPT)
        if event != "missing_marker":
            body["instructions"] = (profile / "AGENTS.md").read_text(encoding="utf-8")
        return json.dumps(body).encode()

    monkeypatch.setattr(probe, "capture_prompt", capture)
    expected = {
        "missing_marker": "did not activate",
        "missing_signal": "escaped detection",
        "wrong_root": "instruction directory changed",
    }
    with pytest.raises(ValueError, match=expected[event]):
        probe.exercise_global(ctx, tmp_path, probe.Inventory((), "empty", 0))
    assert not list(profile.iterdir())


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
    assert listing.owned == ((0, "skills/example/SKILL.md"),) and len(listing.outside) == 2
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
    shared = skill(tmp_path / "shared", enabled=True)
    owned = skill(root / "skills", "added", scope="repo", enabled=True)

    def capture(*items):
        return probe.inventory(result(tmp_path, list(items)), tmp_path, roots=(root,))

    original = capture(shared)
    original.require_fixtures(capture(owned, shared), {"added"})
    for items in (
        [owned, dict(shared, description="changed")],
        [owned, skill(tmp_path / "elsewhere", enabled=True)],
        [shared, dict(owned, enabled=False)],
        [shared, dict(owned, name="unknown")],
        [shared, dict(owned, path=str(tmp_path / "elsewhere/SKILL.md"))],
        [shared, owned, skill(root / "additional")],
    ):
        with pytest.raises(probe.InventoryChanged):
            original.require_fixtures(capture(*items), {"added"})


@pytest.mark.parametrize("swap_fixture", [False, True])
def test_fixture_admission_detects_activation_swaps_even_with_matching_totals(tmp_path, swap_fixture):
    root = tmp_path / "workspace/.codex"

    def capture(*items):
        return probe.inventory(result(tmp_path, list(items)), tmp_path, roots=(root,))

    first = skill(tmp_path / "shared-a", enabled=True)
    second = skill(tmp_path / "shared-b")
    fixture = skill(root / "skills", "added", scope="repo", enabled=True)
    original = capture(first, second)
    frozen = capture(second, fixture, first)
    original.require_fixtures(frozen, {"added"})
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
        original.require_fixtures(changed, {"added"})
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
    frozen = probe.Inventory(("new",), "same", 0, ((2, "skills/new/SKILL.md"),))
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
