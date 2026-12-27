"""Control the actual lookup boundary independently of model outcomes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import _muse_pair as paired
import muse_lookup as lookup
import pytest


@pytest.fixture
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> lookup.Library:
    files = {}
    skills = []
    package = tmp_path / "example.zip"

    def install(path: str, data: bytes) -> None:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        files[path] = {"sha256": paired.sha256(data), "git_blob": True}

    for name, needs in (("fix", ["read-tests"]), ("review", ["read-code", "search-code"])):
        entry = f"library/skills/{name}/SKILL.md"
        folder = f"included/improved/skills/{name}"
        body = f"{folder}/SKILL.md"
        wrapper = (
            f"---\nname: {name}\ndescription: Check callers\nmetadata:\n  source_skill_id: {name}\n---\n"
            f"[maintained instructions](../../../{body})"
        )
        skills.append(
            dict(
                id=name,
                search_name=name,
                search_description="check",
                preview="check",
                entrypoint=entry,
                maintained_entrypoint=body,
            )
        )
        install(entry, wrapper.encode())
        install(body, f"{name} procedure".encode())
        install(folder + "/references/actions.json", paired.encode({"check": needs}))
    for entry, module in (("__main__", "_installed_search"), ("_package_ranking", "_package_ranking")):
        install(f"library/find/{entry}.py", Path(lookup.__file__).with_name(module + ".py").read_bytes())
    version = {"collection_commit": "revision", "variant": "maintained"}
    raw = paired.encode({**version, "routing_version": 3, "files": files, "skills": skills})
    (tmp_path / "package-manifest.json").write_bytes(raw)

    def verify(path: Path, *, installed: Path, rebuild_from: Path) -> dict[str, Any]:
        assert path == package and installed == tmp_path and rebuild_from == lookup.publisher.ROOT
        return {**version, "library": True}

    monkeypatch.setattr(lookup.package_skills, "verify", verify)
    return lookup.Library.verify(package, tmp_path, paired.sha256(raw))


@pytest.mark.parametrize("first", paired.ARMS)
def test_single_early_delivery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, library: lookup.Library, first: str
) -> None:
    monkeypatch.setattr(paired, "MODEL_SHA256", paired.sha256(b"example"))
    monkeypatch.setattr(lookup.repair, "project_issue", lambda *_: "fix check")
    monkeypatch.setattr(lookup.study, "sources", lambda *_: {"src/Run.php": "function fix() {}\n"})
    case = dict(
        inputs={"base_commit": "base"},
        observed={"holds": []},
        issue_sha256="issue",
        source_sha256="archive",
        source_count=1,
    )
    item = lookup.build("id", case, first, library, tmp_path, tmp_path, "example")
    task = item.task
    assert list(task.menu) == ["review"]
    guide = task.menu["review"]
    assert item.plan["route"]["availability"] == dict(eligible=1, missing_actions=1, manual_only=0, undeclared=0)
    assert item.plan["route"]["procedures"] == ["check"]
    assert task.preview("collection") == guide.delivery() + task.preview("default")
    assert "GUIDE" not in task.preview("default") and "GUIDE" not in task.preview("collection")
    answers = [b"GUIDE fix\nFIND fix", b"first draft", b"KEEP", b"FIND fix", b"second draft", b"KEEP"]
    texts = []
    for i, slot in enumerate(item.plan["schedule"]):
        raw = item.body(i, answers[:i])
        (message,) = json.loads(raw)["messages"]
        texts.append(message["content"])
        allowed = slot["condition"] == "collection" and slot["stage"] == "navigate"
        assert texts[-1].count(guide.delivery()) == int(allowed)
        assert "fix procedure" not in texts[-1]
        if i >= 3:
            assert b"first draft" not in raw
        if i % 3:
            steps = answers[i - i % 3 : i]
            assert raw == task.request("default", steps) == task.request("collection", steps)
    lookup.check_delivery(item, texts, answers)
    for i, original in enumerate(texts):
        changed = texts.copy()
        changed[i] = original.removeprefix(guide.delivery()) if guide.body in original else guide.delivery() + original
        with pytest.raises(ValueError, match="delivery"):
            lookup.check_delivery(item, changed, answers)
    for arm in paired.ARMS:
        _, _, info = task.submission(arm, answers[:3])
        assert info["delivered"] == (guide.record() if arm == "collection" else None)


def test_empty_search_never_injects_fallback(library: lookup.Library) -> None:
    menu, route = library.recommend("unrelatedword")
    assert not menu and not route["procedures"]
    task = lookup.Lookup("unrelatedword", {"src/Run.php": "function unrelatedword() {}\n"}, menu, {})
    assert task.request("default", []) == task.request("collection", [])
    assert task.context("collection", b"GUIDE fix")[2]["selection"] == "no_match"
    with pytest.raises(ValueError):
        task.preview("unknown")


@pytest.mark.parametrize(
    "changed",
    [
        "package-manifest.json",
        "library/skills/review/SKILL.md",
        "included/improved/skills/review/SKILL.md",
        "included/improved/skills/review/references/actions.json",
    ],
)
def test_changed_recommendation_input(library: lookup.Library, changed: str) -> None:
    (library.root / changed).write_bytes(b"modified")
    with pytest.raises(ValueError):
        library.recommend("check")


def test_launcher_identity(library: lookup.Library) -> None:
    path = "library/find/__main__.py"
    (library.root / path).write_bytes(b"changed")
    library.manifest["files"][path]["sha256"] = paired.sha256(b"changed")
    raw = paired.encode(library.manifest)
    (library.root / "package-manifest.json").write_bytes(raw)
    with pytest.raises(ValueError, match="implementation"):
        lookup.Library.verify(library.root / "example.zip", library.root, paired.sha256(raw))


@pytest.mark.parametrize("change", ["order", "skip", "repeat", "prior"])
def test_unchanged_allocation(change: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    data, assignments, cases = lookup.cohort(paired.sha256(lookup.PROTOCOL.read_bytes()))
    assert len(cases) == 10 and len(data["plans"]) == 4
    assert [key for key, row in assignments.items() if row] == list(data["plans"])
    plans = data["plans"]
    keys = list(plans)
    if change == "order":
        data["plans"] = dict(reversed(list(plans.items())))
    elif change == "skip":
        plans.pop(keys[-1])
    elif change == "repeat":
        plans[keys[0]] = plans[keys[1]]
    else:
        data["replay_of"] = "0" * 64
    path = tmp_path / "plans.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(lookup, "PROTOCOL", path)
    with pytest.raises(ValueError, match="cohort"):
        lookup.cohort(paired.sha256(path.read_bytes()))


def test_cli_hides_private_inputs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    args = [
        arg
        for name in ("sessions", "controls", "model-file", "package", "installed", "parquet")
        for arg in ("--" + name, str(tmp_path))
    ]
    assert lookup.main([*args, "--manifest-sha256", "invalid", "--json", "audit"]) == 1
    assert capsys.readouterr().out == '{"ok":false}\n'
