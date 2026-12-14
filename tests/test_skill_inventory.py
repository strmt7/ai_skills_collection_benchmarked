from __future__ import annotations

import json
import tomllib
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import _trial_rpc as rpc
import pytest
import qualify_skill_inventory as probe
from _trial_context import TrialContext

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
    elif fault == "plugin":
        item["pluginId"] = "plugin"
    elif fault == "missing_errors":
        del row["errors"]
    else:
        row["errors"] = [{"message": "not all entries loaded"}]
    with pytest.raises(ValueError):
        probe.inventory(observed, tmp_path)


def message(prompt):
    session, turn = str(uuid4()), str(uuid4())
    ids = dict(turn_id=turn, root_turn_id=turn, thread_id=session, session_id=session)
    details = dict(
        **ids,
        installation_id="fixture",
        context_window_id=str(uuid4()),
        window_number=0,
        window_id=session + ":0",
        turn_started_at_unix_ms=12345,
        model=probe.MODEL,
        reasoning_effort=probe.REASONING_EFFORT,
    )
    meta = {
        **ids,
        "x-codex-turn-metadata": json.dumps(details),
        "x-codex-window-id": session + ":0",
        "x-codex-installation-id": "fixture",
    }
    return dict(
        model=probe.MODEL,
        reasoning={"effort": probe.REASONING_EFFORT},
        client_metadata=meta,
        instructions="unchanged",
        tools=[],
        prompt_cache_key=session,
        input=[{"role": "user", "content": [{"type": "input_text", "text": prompt}]}],
    )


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
    assert launched == ([["cli", *rpc.disabled_skills(original.names), "exec", "prompt"]] if post else [])


def test_cli_refuses_missing_qualification_without_claiming_admission(tmp_path, capsys):
    assert probe.main(["--qualification", str(tmp_path), "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is result["complete_trial_boundary_qualified"] is False
    assert result["model_inferences"] == 0


def test_anonymous_inventory_negotiates_a_reload_and_removes_host_metadata(tmp_path, monkeypatch):
    context = TrialContext(tmp_path / "ctrl", tmp_path / "work", tmp_path / "cli", tmp_path / "python", (), {}, {})

    def server(invocation, **streams):
        assert invocation[-4:] == [*rpc.disabled_skills(("owned",)), "app-server", "--stdio"]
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
