"""Verify separation and accounting without using a publisher task as a test fixture."""

import json
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import check_swe_gate as gate
import pytest

LEFT = gate.Task("a", "commit", "first", "rule", "edit")
RIGHT = gate.Task("b", "other", "second", "policy", "patch")
TASKS = {"a": LEFT, "b": RIGHT}
PLAN = {"development": ["a"], "confirmation": ["b"]}


@pytest.mark.parametrize("field", ["repository", "issue", "constraint", "mutation"])
def test_split_detects_independent_overlap_dimensions(field):
    changed = replace(RIGHT, **{field: getattr(LEFT, field)})
    result = gate.check_split({"a": LEFT, "b": changed}, PLAN, set())
    assert result["disjoint"] is False
    assert result["shared"][field] == sum(result["shared"].values()) == 1


@pytest.mark.parametrize("field", ["issue", "mutation"])
def test_confirmation_cannot_multiply_a_defect_by_changing_its_label(field):
    tasks = {**TASKS, "c": gate.Task("c", "third", "case", "limit", "diff")}
    tasks["c"] = replace(tasks["c"], **{field: getattr(RIGHT, field)})
    result = gate.check_split(tasks, {**PLAN, "confirmation": ["b", "c"]}, set())
    assert not any(result["shared"].values()) and result["disjoint"] is False
    assert result["confirmation"]["assignments"] == 2


def test_known_exposure_blocks_an_otherwise_disjoint_plan():
    assert gate.check_split(TASKS, PLAN, {LEFT.issue})["disjoint"] is True
    assert gate.check_split(TASKS, PLAN, {RIGHT.issue})["disjoint"] is False


@pytest.mark.parametrize(
    "plan",
    [
        None,
        {},
        {**PLAN, "extra": []},
        {**PLAN, "development": []},
        {**PLAN, "confirmation": ["b", "b"]},
        {**PLAN, "confirmation": "b"},
        {**PLAN, "confirmation": ["unknown"]},
    ],
)
def test_incomplete_or_ambiguous_plan_is_invalid(plan):
    with pytest.raises((ValueError, KeyError)):
        gate.check_split(TASKS, plan, set())


def write_archive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing_matrix=False) -> Path:
    archive = tmp_path / "source.zip"
    prefix = f"SWE-Gate-{gate.REVISION}/data/"
    info = {"instance_count": 2, "base_context_count": 2, "missing_optional_files": [{"instance_id": "b"}]}
    bases, rows = [], []
    with ZipFile(archive, "x") as target:
        for key, task in TASKS.items():
            bases.append(
                {"instances": [key], "base_key": key, "repo_id": task.repository, "repo_commit": task.revision}
            )
            rows.append(
                {
                    "instance_id": key,
                    "docker_build": {"base_key": key, "status": "recipe_exported"},
                    "repo_id": task.repository,
                }
            )
            path = prefix + f"instances/{key}/swe_if/"
            target.writestr(path + "issue.md", task.issue)
            target.writestr(path + "constraint.md", task.constraint)
            target.writestr(path + "mutant.patch", task.mutation)
        if not missing_matrix:
            target.writestr(prefix + "instances/a/swe_if/validation_matrix.json", "{}")
        target.writestr(prefix + "dataset_info.json", json.dumps(info))
        target.writestr(prefix + "docker_contexts/base_manifest.json", json.dumps({"bases": bases}))
        target.writestr(prefix + "dataset/swe_if_instances.json", json.dumps(rows))
    monkeypatch.setattr(gate, "ARCHIVE_SHA256", sha256(archive.read_bytes()).hexdigest())
    return archive


def test_mismatched_matrices_are_incomplete(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="Incomplete publication"):
        gate.load(write_archive(tmp_path, monkeypatch, missing_matrix=True))


def test_offline_inventory_and_split_never_emit_private_selection(tmp_path, monkeypatch, capsys):
    archive = write_archive(tmp_path, monkeypatch)
    record = tmp_path / "inventory.json"
    monkeypatch.setattr(gate, "RECORD", record)
    args = ["--archive", str(archive), "--json"]
    assert gate.main(args) == 0
    data = json.loads(capsys.readouterr().out)
    assert data.pop("ok") is True
    assert data["assignments"] == 2 and data["missing_matrices"] == 1 and data["model_invocations"] == 0
    record.write_text(json.dumps(data), encoding="utf-8")
    plan = tmp_path / "plan.json"
    args.extend(["--check", "--split", str(plan)])
    for assigned, code in [(["b"], 0), (["a"], 1), (["private-input"], 2)]:
        plan.write_text(json.dumps({**PLAN, "confirmation": assigned}), encoding="utf-8")
        assert gate.main(args) == code
        out = capsys.readouterr().out
        assert json.loads(out)["ok"] is (code == 0) and "private-input" not in out
    plan.write_text(json.dumps(PLAN), encoding="utf-8")
    record.write_text(json.dumps({**data, "model_invocations": False}), encoding="utf-8")
    assert gate.main(args) == 2
    archive.write_bytes(archive.read_bytes() + b" ")
    assert gate.main(args[:3]) == 2
