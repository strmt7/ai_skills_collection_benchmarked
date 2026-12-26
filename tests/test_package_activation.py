"""Package discovery and first-request controls. No model or client needed."""

from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager, nullcontext
from dataclasses import replace

import pytest
import qualify_package_activation as probe
import qualify_skill_inventory as inventory
import qualify_trial_context as native
from _trial_context import TrialContext

from tests.native_request import message


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def installed(tmp_path, library):
    workspace = tmp_path / "work Ω"
    profile = tmp_path / "private"
    (profile / "profile").mkdir(parents=True)
    workspace.mkdir()
    context = TrialContext(
        profile, workspace, tmp_path / "cli", tmp_path / "python", (), {"CODEX_HOME": str(profile / "profile")}, {}
    )
    aliases = ["skill-library"] if library else ["one", "two"]
    instructions = b"Installed package instructions"
    (workspace / "AGENTS.md").write_bytes(instructions)
    files = {"AGENTS.md": {"sha256": sha(instructions)}}
    for alias in [*probe.package_skills.TOOL_SKILLS, *aliases]:
        path = f".agents/skills/{alias}/SKILL.md"
        data = f"---\nname: {alias}\ndescription: >-\n  Résumé for\n  {alias}.\n---\n\nRésumé {alias}\n".encode()
        (workspace / path).parent.mkdir(parents=True)
        (workspace / path).write_bytes(data)
        files[path] = {"sha256": sha(data)}
    (workspace / probe.package_skills.MANIFEST).write_bytes(encoded({"files": files}))
    return context, aliases


def simulate(monkeypatch, context, defect=""):
    files = sorted((context.workspace / ".agents/skills").glob("*/SKILL.md"))
    external = "private-user-entry"
    names = tuple(sorted([external, *(p.parent.name for p in files)]))
    calls: list[tuple[str, ...]] = []
    active_replies: list[bytes] = []

    def discover(ctx, parent, disabled=()):
        enabled = set(names) - set(disabled)
        owned = tuple(inventory.Fixture(2, f"skills/{p.parent.name}/SKILL.md", p.parent.name, "repo") for p in files)
        if defect == "missing":
            owned = owned[:-1]
        if defect == "outside" and len(enabled) == 1:
            enabled = {external}
        if defect == "other-installed" and len(enabled) == 1:
            enabled = {"two"}
        fingerprint = "changed" if defect == "drift" and len(calls) >= 6 else "original"
        descriptions = {entry: f"Résumé for {entry.name}." for entry in owned}
        if defect == "description":
            descriptions[owned[0]] = "Unrelated skill."
        if defect == "swap":
            a, b = owned[-2:]
            descriptions[a], descriptions[b] = descriptions[b], descriptions[a]
        if defect == "omitted":
            del descriptions[owned[-1]]
        return inventory.Inventory(
            names,
            fingerprint,
            len(enabled),
            owned,
            (("external", "user"),),
            frozenset({"external"}) if external in enabled else frozenset(),
            frozenset(entry for entry in owned if entry.name in enabled),
            frozenset(descriptions.items()),
        )

    def send(ctx, output, disabled, prompt):
        assert external in disabled
        request = message(prompt)
        calls.append(tuple(sorted(set(names) - set(disabled))))
        if defect == "startup" and len(calls) == 2:
            request["instructions"] = "new"
        if len(calls) >= 5:
            if defect == "shared-settings":
                request["instructions"] = "unexpected private policy"
            if defect == "shared-prefix":
                request["input"].insert(0, {"role": "developer", "content": []})
            if defect == "shared-envelope":
                request["input"][-1]["extra"] = "unexpected private metadata"
        if len(calls) > 2 and defect == "all-pairs":
            request["tools"] = [{"type": "unexpected-tool"}]
        if len(calls) > 2 and defect == "malformed":
            return b'{"input":[]}'
        if len(calls) > 2 and not calls[-1]:
            if defect == "negative":
                request["input"][-1]["content"][0]["text"] = "wrong task"
            if defect == "contaminated":
                request["input"].insert(0, {"role": "user", "content": [{"type": "input_text", "text": "<skill>"}]})
        if calls[-1]:
            (name,) = calls[-1]
            path = ctx.workspace / ".agents/skills" / name / "SKILL.md"
            body = path.read_bytes().decode()
            text = f"<skill>\n<name>{name}</name>\n<path>{path}</path>\n{body}\n</skill>"
            if defect == "file":
                text = text.replace("Résumé", "Wrong")
            if defect == "settings":
                request["tools"] = [{"type": "new-tool"}]
            if defect == "prefix":
                request["input"][0]["other"] = True
            if defect != "absent":
                request["input"].append(
                    {"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}
                )
            if defect == "duplicate":
                request["input"].append(request["input"][-1])
            if defect == "extra":
                request["input"].append({"role": "developer", "content": [{"text": "private unexpected text"}]})
            if defect == "replaced":
                request["input"].pop(-2)
            if defect == "replay" and active_replies:
                return active_replies[0]
            active_replies.append(encoded(request))
        return encoded(request)

    monkeypatch.setattr(inventory, "capture_prompt", send)
    monkeypatch.setattr(inventory, "discover", discover)

    def guard(*args, package_sha256):
        assert package_sha256 == sha((context.workspace / "AGENTS.md").read_bytes())
        return nullcontext()

    monkeypatch.setattr(inventory, "guarded_inventory", guard)
    return calls


@pytest.mark.parametrize("drift", ["none", "disabled", "restored"])
def test_omission_requires_both_closing_discovery_checks(tmp_path, monkeypatch, drift):
    context, _ = installed(tmp_path, False)
    calls = simulate(monkeypatch, context, "absent")
    discover = inventory.discover
    closing = []

    @contextmanager
    def observe(*args, **kwargs):
        yield
        closing.append("disabled")
        if drift == "disabled":
            raise inventory.InventoryChanged("Disabled discovery changed")

    def restored(ctx, parent, disabled=()):
        state = discover(ctx, parent, disabled)
        if not disabled and len(calls) >= 4:
            closing.append("restored")
            if drift == "restored":
                raise inventory.InventoryChanged("Restored discovery changed")
        return state

    monkeypatch.setattr(inventory, "guarded_inventory", observe)
    monkeypatch.setattr(inventory, "discover", restored)
    if drift == "none":
        with pytest.raises(probe.PairFailure) as failure:
            probe._exercise(context, {"skills": 2}, None)
        assert failure.value.observation is not None
        assert failure.value.observation["exact_wrapper_messages"] == 0
    else:
        with pytest.raises(inventory.InventoryChanged, match="discovery changed"):
            probe._exercise(context, {"skills": 2}, None)
    assert closing == (["disabled"] if drift == "disabled" else ["disabled", "restored"])
    assert len(calls) == 4


@pytest.mark.parametrize("first_omitted", [True, False])
@pytest.mark.parametrize("change", ["identity", "enabled"])
def test_repeat_stops_before_prompt_when_an_outside_skill_is_replaced(
    tmp_path, monkeypatch, capsys, first_omitted, change
):
    requests: list[list[tuple[str, ...]]] = []

    def exercise(qualification, archive, name, series, enabled_first, linked):
        trial = tmp_path / str(len(requests))
        trial.mkdir()
        context, _ = installed(trial, False)
        defect = "absent" if first_omitted and not requests else ""
        requests.append(simulate(monkeypatch, context, defect))
        discover = inventory.discover

        def discovery(ctx, parent, disabled=()):
            state = discover(ctx, parent, disabled)
            if len(requests) == 1:
                return state
            if change == "enabled":
                return replace(state, enabled=state.enabled - len(state.outside_enabled), outside_enabled=frozenset())
            active = frozenset({"private-replacement"}) if state.outside_enabled else frozenset()
            return replace(state, outside=(("private-replacement", "user"),), outside_enabled=active)

        monkeypatch.setattr(inventory, "discover", discovery)
        identity = {"cli_sha256": "a" * 64, "qualification_sha256": "b" * 64, "source_sha256": {}}
        try:
            result = probe._exercise(context, {"skills": 2}, name, series, enabled_first, linked)
        except probe.PairFailure as error:
            error.verified_inputs = {"archive_sha256": "c" * 64, **identity}
            raise
        return {"ok": True, **identity, "package": {"sha256": "c" * 64}, **result}

    monkeypatch.setattr(probe, "qualify", exercise)
    args = ["--qualification", str(tmp_path), "--archive", str(tmp_path), "--name", "one", "--repeat", "3"]
    assert probe.main([*args, "--json"]) == 1
    raw = capsys.readouterr().out
    assert "private" not in raw
    report = json.loads(raw)
    assert len(report["attempts"]) == 2 and report["requested"] == 3
    assert report["stopped"] and report["attempts"][1]["error"] == "Outside skill inventory changed"
    assert report["passed"] == int(not first_omitted)
    assert len(requests[0]) == 4 and not requests[1]


@pytest.mark.parametrize(("library", "name"), [(False, None), (True, None), (False, "two")])
def test_explicit_delivery_preserves_each_prompt_and_reports_scope(monkeypatch, tmp_path, library, name):
    context, aliases = installed(tmp_path, library)
    calls = simulate(monkeypatch, context)
    report = probe._exercise(context, {"library": library, "skills": 2}, name)
    selected = [name] if name else aliases
    assert [r["name"] for r in report["checked_entrypoints"]] == selected
    assert report["available_entrypoints"] == len(aliases)
    assert report["instructions_sha256"] == sha(b"Installed package instructions")
    assert report["distinct_sessions"] == len(calls) == 2 + 2 * len(selected)
    assert report["outside_by_scope"] == {"user": 1, "repo": 0}
    assert "private-user-entry" not in json.dumps(report)
    assert calls[:4] == [(), (), (), (selected[0],)]
    if len(selected) == 2:
        assert calls[4:] == [("two",), ()]


@pytest.mark.parametrize(
    "metadata", ["name: two", "name: two\ndescription: 3", "name: one\ndescription: A", "name: two\ndescription: ' '"]
)
def test_invalid_unselected_entrypoint_stops_before_discovery(tmp_path, monkeypatch, metadata):
    context, _ = installed(tmp_path, False)
    relative = ".agents/skills/two/SKILL.md"
    raw = f"---\n{metadata}\n---\n".encode()
    (context.workspace / relative).write_bytes(raw)
    path = context.workspace / probe.package_skills.MANIFEST
    manifest = json.loads(path.read_bytes())
    manifest["files"][relative]["sha256"] = sha(raw)
    path.write_bytes(encoded(manifest))
    monkeypatch.setattr(inventory, "discover", lambda *_: pytest.fail("Started discovery with invalid metadata"))
    with pytest.raises(probe.ActivationError, match="routing metadata"):
        probe._exercise(context, {"skills": 2}, "one")


@pytest.mark.parametrize("library", [False, True])
@pytest.mark.parametrize("defect", ["description", "swap", "omitted"])
def test_mismatched_routing_stops_before_requests(tmp_path, monkeypatch, library, defect):
    context, aliases = installed(tmp_path, library)
    calls = simulate(monkeypatch, context, defect)
    with pytest.raises(inventory.InventoryChanged, match="description"):
        probe._exercise(context, {"skills": 2, "library": library}, aliases[0])
    assert not calls


@pytest.mark.parametrize(
    "defect",
    [
        "startup",
        "missing",
        "outside",
        "drift",
        "file",
        "negative",
        "contaminated",
        "malformed",
        "settings",
        "prefix",
        "absent",
        "replay",
        "digest",
        "unknown",
    ],
)
def test_failed_controls_are_never_counted(tmp_path, monkeypatch, defect):
    context, _ = installed(tmp_path, False)
    calls = simulate(monkeypatch, context, defect)
    if defect == "digest":
        (context.workspace / ".agents/skills/one/SKILL.md").write_bytes(b"changed")
    with pytest.raises(ValueError):
        probe._exercise(context, {"skills": 2}, "unknown" if defect == "unknown" else None)
    if defect in {"missing", "unknown", "digest"}:
        assert not calls
    if defect == "startup":
        assert len(calls) == 2


@pytest.mark.parametrize("change", ["none", "archive", "qualification", "cleanup", "source", "context"])
@pytest.mark.parametrize("failure", ["pair", "startup", None])
def test_qualification_rechecks_inputs_and_cleanup(tmp_path, monkeypatch, change, capsys, failure):
    record = tmp_path / "qualification.json"
    record.write_bytes(
        encoded({"cli": str(tmp_path), "python": str(tmp_path), "git": str(tmp_path), "cli_sha256": "a" * 64})
    )
    archive = tmp_path / "skills.zip"
    archive.write_bytes(b"original")
    parent = tmp_path / "temporary"

    @contextmanager
    def paths():
        parent.mkdir()
        yield parent / "workspace", parent / "home"
        if change != "cleanup":
            parent.rmdir()

    monkeypatch.setattr(probe, "temporary_trial_paths", paths)
    monkeypatch.setattr(native, "check", lambda *_: {"ok": change != "context"})
    monkeypatch.setattr(native, "initialize_fixture", lambda *_: None)
    monkeypatch.setattr(probe, "create_context", lambda *_: None)
    monkeypatch.setattr(probe.package_skills, "extract", lambda path, _: {"sha256": sha(path.read_bytes())})
    sources = iter([{"a": "first"}, {"a": "changed" if change == "source" else "first"}])
    monkeypatch.setattr(probe, "_sources", lambda: next(sources))

    def exercise(*args):
        if change == "archive":
            archive.write_bytes(b"replacement")
        if change == "qualification":
            record.write_bytes(b"changed")
        if failure == "startup":
            raise probe.StartupFailure(ValueError("private content"), "startup", 5)
        if failure == "pair":
            raise probe.PairFailure(ValueError("private content"), 0, 1, False)
        return {"available_entrypoints": 1, "checked_entrypoints": [{}], "discovered_outside_watched_trees": 1}

    monkeypatch.setattr(probe, "_exercise", exercise)
    status = probe.main(["--qualification", str(tmp_path), "--archive", str(archive), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert status == int(change != "none" or failure is not None)
    assert report["ok"] == (change == "none" and failure is None)
    if change == "none" and failure:
        assert report["verified_inputs"] == {
            "archive_sha256": sha(b"original"),
            "cli_sha256": "a" * 64,
            "qualification_sha256": sha(record.read_bytes()),
            "source_sha256": {"a": "first"},
        }
        assert report["error"] == "ValueError"
        assert ("failed_startup" in report) == (failure == "startup")
    else:
        assert "verified_inputs" not in report
        assert "failed_pair" not in report
        assert "failed_startup" not in report
    assert "private" not in json.dumps(report)
    assert not report["complete_trial_boundary_qualified"]
    assert str(tmp_path) not in json.dumps(report)
    if report["ok"]:
        assert report["model_inferences"] == 0


@pytest.mark.parametrize(
    ("defect", "position"),
    [("all-pairs", 1), ("shared-settings", 2), ("shared-prefix", 2), ("shared-envelope", 2)],
)
def test_identical_changes_to_both_arms_do_not_escape_the_startup_control(tmp_path, monkeypatch, defect, position):
    context, _ = installed(tmp_path, False)
    calls = simulate(monkeypatch, context, defect)
    with pytest.raises(probe.PairFailure, match="baseline") as caught:
        probe._exercise(context, {"skills": 2}, None)
    assert caught.value.details == {"position": position, "selected": 2, "positive_first": position == 2}
    assert len(calls) == 2 + 2 * position
    assert "private" not in str(caught.value)


def test_private_exception_text_is_not_published(monkeypatch, tmp_path, capsys):
    def failure(*args):
        raise ValueError("private-path")

    monkeypatch.setattr(probe, "qualify", failure)
    status = probe.main(["--qualification", str(tmp_path), "--archive", str(tmp_path)])
    assert status == 1
    assert "private-path" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("defect", "diagnostic"),
    [("file", "wrapper"), ("prefix", "prefix"), ("absent", "count"), ("settings", "settings")],
)
def test_failed_pair_identifies_stage_and_position_without_request_content(
    tmp_path, monkeypatch, capsys, defect, diagnostic
):
    context, _ = installed(tmp_path, False)
    simulate(monkeypatch, context, defect)

    def exercise(*args):
        return probe._exercise(context, {"skills": 2}, None)

    monkeypatch.setattr(probe, "qualify", exercise)
    code = probe.main(["--qualification", str(tmp_path), "--archive", str(tmp_path), "--json"])
    raw = capsys.readouterr().out
    report = json.loads(raw)
    assert code == 1 and not report["ok"] and not report["complete_trial_boundary_qualified"]
    assert report["failed_pair"] == {"position": 1, "selected": 2, "positive_first": False}
    assert diagnostic in report["error"].lower()
    assert "private-user-entry" not in raw and tmp_path.name not in raw and "Wrong" not in raw
    assert "checked_entrypoints" not in report


@pytest.mark.parametrize("position,phase", [(1, "startup"), (2, "replay")])
def test_failed_startup_is_not_a_pair_result(tmp_path, monkeypatch, capsys, position, phase):
    context, _ = installed(tmp_path, False)
    calls = simulate(monkeypatch, context)
    request = probe._request

    def capture(*args):
        if len(calls) + 1 == position:
            raise OSError("private-path")
        return request(*args)

    monkeypatch.setattr(probe, "_request", capture)
    monkeypatch.setattr(probe, "qualify", lambda *_: probe._exercise(context, {"skills": 2}, "one"))
    assert probe.main(["--qualification", str(tmp_path), "--archive", str(tmp_path), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["failed_startup"] == {"phase": phase, "installed_entrypoints": 5}
    assert report["error"] == "OSError"
    assert not report["ok"] and not report["complete_trial_boundary_qualified"]
    assert not {"activation_observation", "failed_pair", "checked_entrypoints", "verified_inputs"} & report.keys()


def test_second_pair_diagnostic_preserves_order_and_hides_private_errors(tmp_path, monkeypatch, capsys):
    context, _ = installed(tmp_path, False)
    simulate(monkeypatch, context)
    pair = probe._check_pair

    def fail_second(*args):
        if args[2].parent.name == "two":
            raise ValueError("private content")
        return pair(*args)

    monkeypatch.setattr(probe, "_check_pair", fail_second)
    monkeypatch.setattr(probe, "qualify", lambda *_: probe._exercise(context, {"skills": 2}, None))
    assert probe.main(["--qualification", str(tmp_path), "--archive", str(tmp_path), "--json"]) == 1
    raw = capsys.readouterr().out
    assert "private" not in raw
    report = json.loads(raw)
    assert report["failed_pair"] == {"position": 2, "selected": 2, "positive_first": True}
    assert report["error"] == "ValueError"
    assert "activation_observation" not in report


@pytest.mark.parametrize(
    ("defect", "enabled", "matched", "preserved"),
    [
        ("absent", 1, 0, True),
        ("file", 2, 0, True),
        ("duplicate", 3, 2, True),
        ("extra", 3, 1, True),
        ("replaced", 1, 1, False),
        ("prefix", 2, 1, False),
    ],
)
def test_message_diagnostics_distinguish_omission_from_unrelated_changes(
    tmp_path, monkeypatch, capsys, defect, enabled, matched, preserved
):
    context, _ = installed(tmp_path, False)
    simulate(monkeypatch, context, defect)
    monkeypatch.setattr(probe, "qualify", lambda *_: probe._exercise(context, {"skills": 2}, None))
    assert probe.main(["--qualification", str(tmp_path), "--archive", str(tmp_path), "--json"]) == 1
    raw = capsys.readouterr().out
    report = json.loads(raw)
    entry = context.workspace / ".agents/skills/one/SKILL.md"
    assert report["activation_observation"] == {
        "entry_sha256": sha(entry.read_bytes()),
        "disabled_messages": 1,
        "enabled_messages": enabled,
        "original_prefix_preserved": preserved,
        "exact_wrapper_messages": matched,
    }
    assert not report["ok"] and not report["complete_trial_boundary_qualified"]
    assert all(value not in raw for value in ("private", "Wrong", tmp_path.name, "Use $", "<skill>"))


@pytest.mark.parametrize(
    ("outcomes", "passed", "stopped"),
    [
        (["pass", "pass", "pass"], 3, None),
        (["pass", "missing", "pass"], 2, None),
        (["missing", "missing", "missing"], 0, None),
        (["pass", "drift"], 2, "Inputs changed"),
        (["missing", "drift"], 1, "Inputs changed"),
        (["pass", "outside"], 2, "Successful observations differ"),
        (["pass", "error"], 1, "Control failed"),
    ],
)
def test_repeated_installations_retain_failures_and_reject_drift(
    tmp_path, monkeypatch, capsys, outcomes, passed, stopped
):
    observed: list[str] = []

    def exercise(qualification, archive, name, series, enabled_first, linked):
        assert name == "one"
        assert series is not None
        case = outcomes[len(observed)]
        observed.append(case)
        if case == "error":
            raise OSError("private path")
        identity = {"cli_sha256": "a" * 64, "qualification_sha256": "b" * 64, "source_sha256": {"checker": "c" * 64}}
        if case == "missing":
            message = {"role": "user", "content": [{"text": "private prompt"}]}
            mismatch = probe.MessageDifference("Unexpected activated message count", "d" * 64, [message], [message], {})
            failure = probe.PairFailure(mismatch, 0, 1, enabled_first)
            failure.verified_inputs = {"archive_sha256": "e" * 64, **identity}
            raise failure
        return {
            "ok": True,
            "package": {"sha256": ("f" if case == "drift" else "e") * 64},
            "checked_entrypoints": [{"positive_first": enabled_first}],
            "discovered_outside_watched_trees": int(case == "outside"),
            **identity,
        }

    monkeypatch.setattr(probe, "qualify", exercise)
    args = ["--qualification", str(tmp_path), "--archive", str(tmp_path), "--name", "one", "--repeat", "3"]
    assert probe.main([*args, "--json"]) == int(passed != 3)
    raw = capsys.readouterr().out
    assert "private" not in raw
    result = json.loads(raw)
    assert observed == outcomes
    assert result["ok"] is (passed == 3)
    assert result["requested"] == 3 and result["passed"] == passed
    assert len(result["attempts"]) == len(outcomes)
    assert [row["ok"] for row in result["attempts"]] == [case not in {"missing", "error"} for case in outcomes]
    assert not result["complete_trial_boundary_qualified"] and result["model_inferences"] == 0
    if stopped:
        assert result["stopped"].startswith(stopped)
    else:
        assert result["stopped"] is None
    observed.clear()
    assert probe.main(args) == int(passed != 3)
    assert f"Passed {passed} of 3 requested checks" in capsys.readouterr().out


@pytest.mark.parametrize("count", ["0", "-1", "1.5"])
def test_invalid_repetition_count_fails_before_client_start(count, tmp_path, monkeypatch):
    monkeypatch.setattr(probe, "qualify", lambda *_: pytest.fail("unexpected launch"))
    with pytest.raises(SystemExit) as caught:
        probe.main(["--qualification", str(tmp_path), "--archive", str(tmp_path), "--repeat", count])
    assert caught.value.code == 2


@pytest.mark.parametrize("name", [None, "two"])
def test_crossover_reverses_real_pairs_and_preserves_reports(tmp_path, monkeypatch, capsys, name):
    runs: list[list[tuple[str, ...]]] = []

    def exercise(qualification, archive, selected, series, enabled_first, linked):
        context, _ = installed(tmp_path / str(len(runs)), False)
        runs.append(simulate(monkeypatch, context))
        result = probe._exercise(context, {"skills": 2}, selected, series, enabled_first, linked)
        return dict(
            result, ok=True, package={"sha256": "a"}, cli_sha256="b", qualification_sha256="c", source_sha256={}
        )

    monkeypatch.setattr(probe, "qualify", exercise)
    args = [
        "--qualification",
        str(tmp_path),
        "--archive",
        str(tmp_path),
        "--json",
        "--order",
        "crossover",
        "--repeat",
        "2",
    ]
    assert probe.main(args + (["--name", name] if name else [])) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["order"] == "crossover" and report["passed"] == 2
    for i, attempt in enumerate(report["attempts"]):
        expected: list[tuple[str, ...]] = [(), ()]
        for j, pair in enumerate(attempt["checked_entrypoints"]):
            first = (i + j) % 2 == 1
            assert pair["positive_first"] is first
            on = (pair["name"],)
            expected.extend([on, ()] if first else [(), on])
        assert runs[i] == expected


@pytest.mark.parametrize("defect", ["absent", "settings"])
def test_enabled_first_replay_reports_the_order_on_failure(tmp_path, monkeypatch, capsys, defect):
    context, _ = installed(tmp_path, False)
    calls = simulate(monkeypatch, context, defect)

    def exercise(qualification, archive, name, series, enabled_first, linked):
        return probe._exercise(context, {"skills": 2}, name, series, enabled_first, linked)

    monkeypatch.setattr(probe, "qualify", exercise)
    args = ["--qualification", str(tmp_path), "--archive", str(tmp_path), "--name", "two", "--json"]
    assert probe.main([*args, "--order", "enabled-first"]) == 1
    assert calls == [(), (), ("two",), ()]
    assert json.loads(capsys.readouterr().out)["failed_pair"] == {"position": 1, "selected": 1, "positive_first": True}


@pytest.mark.parametrize("count", ["1", "3"])
def test_crossover_rejects_unpaired_installations(tmp_path, monkeypatch, count):
    monkeypatch.setattr(probe, "qualify", lambda *_: pytest.fail("unexpected launch"))
    with pytest.raises(SystemExit) as exc:
        probe.main(
            ["--qualification", str(tmp_path), "--archive", str(tmp_path), "--order", "crossover", "--repeat", count]
        )
    assert exc.value.code == 2


@pytest.mark.parametrize(
    ("drift", "reason"),
    [("order", "Observed pair order"), ("body", "Successful observations differ"), ("type", "Observed pair order")],
)
def test_crossover_accepts_only_scheduled_variation(tmp_path, monkeypatch, capsys, drift, reason):
    def exercise(qualification, archive, name, series, enabled_first, linked):
        first = enabled_first
        if enabled_first and drift == "type":
            first = 1
        if enabled_first and drift == "order":
            first = False
        return {
            "ok": True,
            "package": {"sha256": "a"},
            "cli_sha256": "b",
            "qualification_sha256": "c",
            "source_sha256": {},
            "checked_entrypoints": [
                {"positive_first": first, "sha256": "changed" if enabled_first and drift == "body" else "same"}
            ],
        }

    monkeypatch.setattr(probe, "qualify", exercise)
    args = [
        "--qualification",
        str(tmp_path),
        "--archive",
        str(tmp_path),
        "--json",
        "--order",
        "crossover",
        "--repeat",
        "2",
    ]
    assert probe.main(args) == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["ok"] and result["stopped"].startswith(reason)
    assert len(result["attempts"]) == 2


@pytest.mark.parametrize("change", ["date", "settings", "second", "metadata", "invalid", "embedded", "role", "extra"])
def test_environment_date_diagnostic_never_accepts_a_mismatch_or_echoes_content(change):
    def row(day):
        text = (
            f"<environment_context>\n  <cwd>private</cwd>\n  <current_date>{day}</current_date>\n</environment_context>"
        )
        if change == "embedded":
            text = "quoted: " + text
        return {"role": "user", "type": "message", "content": [{"type": "input_text", "text": text}]}

    before = [row("2026-12-17")]
    after = [row("2026-02-31" if change == "invalid" else "2026-12-18")]
    if change == "metadata":
        after[0]["content"][0]["other"] = "private"
    elif change == "second":
        before.append({"ok": True})
        after.append({"ok": 1})
    elif change == "role":
        after[0]["role"] = "developer"
    elif change == "extra":
        after.append(row("2026-12-19"))
    with pytest.raises(probe.ActivationError) as caught:
        probe._require_baseline(("changed" if change == "settings" else "same", after), ("same", before), "baseline")
    assert ("environment date changed" in str(caught.value)) is (change == "date")
    assert "private" not in str(caught.value)


def test_wrong_enabled_entry_stops_before_pair_capture(tmp_path, monkeypatch):
    context, _ = installed(tmp_path, False)
    calls = simulate(monkeypatch, context, "other-installed")
    with pytest.raises(probe.PairFailure, match="requested installed skill"):
        probe._exercise(context, {"skills": 2}, "one")
    assert calls == [(), ()]


@pytest.mark.parametrize("linked", [True, False])
def test_mention_form_is_identical_in_both_requests(tmp_path, monkeypatch, capsys, linked):
    context, _ = installed(tmp_path, False)
    simulate(monkeypatch, context)
    requests = []
    capture = inventory.capture_prompt

    def observe(ctx, output, disabled, prompt):
        requests.append(prompt)
        return capture(ctx, output, disabled, prompt)

    def exercise(qualification, archive, name, series, enabled_first, linked):
        result = probe._exercise(context, {"skills": 2}, name, series, enabled_first, linked)
        return dict(result, ok=True)

    monkeypatch.setattr(inventory, "capture_prompt", observe)
    monkeypatch.setattr(probe, "qualify", exercise)
    args = ["--qualification", str(tmp_path), "--archive", str(tmp_path), "--name", "one", "--json"]
    assert probe.main(args + (["--linked"] if linked else [])) == 0
    raw = capsys.readouterr().out
    assert str(tmp_path) not in raw and tmp_path.name not in raw
    assert json.loads(raw)["mention"] == ("linked" if linked else "name")
    path = context.workspace / ".agents/skills/one/SKILL.md"
    mention = f"[$one]({path})" if linked else "$one"
    assert requests[2:] == [f"Use {mention} to review the request. Do not edit."] * 2


def test_linked_path_rejection_never_changes_the_invocation_mode(tmp_path):
    entry = tmp_path / "private)folder" / "one" / "SKILL.md"
    assert probe._activation_prompt(entry, False).startswith("Use $one ")
    with pytest.raises(probe.ActivationError, match="cannot be represented") as error:
        probe._activation_prompt(entry, True)
    assert "private" not in str(error.value)


def composition(tmp_path, monkeypatch):
    archives = {}
    paths = [tmp_path / "private-A.zip", tmp_path / "private-B.zip"]
    for path, extra in zip(paths, ("alpha", "beta"), strict=True):
        path.write_bytes(extra.encode())
        skills = {k: {"entrypoint": f".agents/skills/{k}/SKILL.md", "id": k} for k in ("one", extra)}
        files = {row["entrypoint"]: {"sha256": k} for k, row in skills.items()}
        files["tools/controller.py"] = {"sha256": "unchanged"}
        archives[path] = probe._Package(sha(path.read_bytes()), "rev", skills, files)
    monkeypatch.setattr(probe, "_package", archives.__getitem__)
    args = ["--archive", str(paths[0]), "--compare-archive", str(paths[1]), "--qualification", str(tmp_path), "--json"]
    return args, archives


@pytest.mark.parametrize("defect", ["revision", "resource", "support", "same", "name", "provenance"])
def test_unmatched_packages_do_not_launch(tmp_path, monkeypatch, capsys, defect):
    args, archives = composition(tmp_path, monkeypatch)
    first, second = archives
    item = archives[second]
    if defect == "revision":
        archives[second] = replace(item, revision="another")
    elif defect == "resource":
        item.files["included/improved/skills/one/example.py"] = {"sha256": "extra"}
    elif defect == "support":
        item.files["tools/controller.py"]["sha256"] = "changed"
    elif defect == "same":
        archives[second] = archives[first]
    elif defect == "name":
        del item.skills["one"]
    else:
        item.skills["one"]["id"] = "other"
    monkeypatch.setattr(probe, "qualify", lambda *_: pytest.fail("unexpected launch"))
    assert probe.main(args + ["--name", "one"]) == 1
    raw = capsys.readouterr().out
    assert "private" not in raw and not json.loads(raw)["ok"]


@pytest.mark.parametrize(
    "flags", [[], ["--name", "one", "--order", "disabled-first"], ["--name", "one", "--repeat", "1"]]
)
def test_comparison_has_a_fixed_schedule(tmp_path, monkeypatch, flags):
    args, _ = composition(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as exc:
        probe.main(args + flags)
    assert exc.value.code == 2


@pytest.mark.parametrize(
    ("change", "count"),
    [("pass", 4), ("omission", 4), ("drift", 2), ("swap", 2), ("checker", 2), ("closing", 4), ("before", 1)],
)
def test_comparison_keeps_failures_and_binds_both_packages(tmp_path, monkeypatch, capsys, change, count):
    args, archives = composition(tmp_path, monkeypatch)
    first, second = archives
    calls = []

    def exercise(qualification, archive, name, series, enabled_first, linked):
        calls.append((archive, enabled_first, series))
        assert name == "one" and not linked and series is calls[0][2]
        if change == "before" and len(calls) == 1:
            second.unlink()
        if change == "closing" and len(calls) == 4:
            second.write_bytes(b"changed")
        identity = dict(cli_sha256="client", qualification_sha256="qualification", source_sha256={"checker": "v1"})
        if change == "checker" and archive == second:
            identity["source_sha256"] = {"checker": "v2"}
        digest = archives[first if change == "swap" else archive].digest
        if change == "omission" and not enabled_first:
            failure = probe.PairFailure(probe.MessageDifference("missing", "one", [], [], {}), 0, 1, enabled_first)
            failure.verified_inputs = dict(archive_sha256=digest, **identity)
            raise failure
        pair = dict(sha256="wrong" if change == "drift" and archive == second else "one", positive_first=enabled_first)
        return dict(ok=True, package={"sha256": digest}, checked_entrypoints=[pair], **identity)

    monkeypatch.setattr(probe, "qualify", exercise)
    assert probe.main(args + ["--name", "one"]) == int(change != "pass")
    raw = capsys.readouterr().out
    assert "private" not in raw
    report = json.loads(raw)
    assert report["schedule"] == list("ABBA")
    assert len(report["attempts"]) == len(calls) == count
    assert [(a, b) for a, b, _ in calls] == [(first, False), (second, True), (second, False), (first, True)][:count]
    assert report["ok"] is (change == "pass")
    assert (report["stopped"] is None) == (change in {"pass", "omission"})
    if change == "omission":
        assert report["passed"] == 2
        assert [trial["ok"] for trial in report["attempts"]] == [False, True, False, True]
