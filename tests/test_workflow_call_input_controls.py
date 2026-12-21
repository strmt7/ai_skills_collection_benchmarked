"""Check that workflow-type controls do not accept invalid evidence."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "benchmarks/component-controls/workflow-call-inputs/controls.py"
SPEC = importlib.util.spec_from_file_location("workflow_call_input_controls", PATH)
assert SPEC is not None and SPEC.loader is not None
controls = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(controls)


def fake_success(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
    output = "1.7.12\n" if "-version" in args else "[]"
    return subprocess.CompletedProcess(args, 0, output, "")


def test_control_rejects_linter_that_accepts_everything(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(controls.subprocess, "run", fake_success)
    with pytest.raises(ValueError, match="workflow_call-choice: unexpected actionlint result"):
        controls.run(tmp_path / "fake-actionlint", tmp_path)


def test_changed_source_template_is_not_admitted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    stale = tmp_path / "template.yml"
    stale.write_bytes(controls.TEMPLATE.read_bytes() + b"\n# changed\n")
    monkeypatch.setattr(controls, "TEMPLATE", stale)
    monkeypatch.setattr(controls.subprocess, "run", fake_success)
    with pytest.raises(ValueError, match="source template changed"):
        controls.run(tmp_path / "fake-actionlint", tmp_path)


def test_missing_maintained_example_is_not_admitted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    skill = tmp_path / "SKILL.md"
    skill.write_text("No YAML example.\n", encoding="utf-8")
    monkeypatch.setattr(controls, "SKILL", skill)
    monkeypatch.setattr(controls.subprocess, "run", fake_success)
    with pytest.raises(ValueError, match="one maintained YAML workflow example"):
        controls.run(tmp_path / "fake-actionlint", tmp_path)


def test_recorded_platform_controls_bind_inputs_and_expected_outcomes() -> None:
    record = json.loads((ROOT / "artifacts/research/2026-11-02/workflow-call-inputs/qualification.json").read_bytes())
    assert (
        record["source_template_sha256"]
        == hashlib.sha256(controls.TEMPLATE.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    )
    windows = record["runs"]["windows"]["outcomes"]
    linux = record["runs"]["linux"]["outcomes"]
    assert windows == linux
    assert len(windows) == 16
    assert {case["case"] for case in windows if case["exit_code"] != 0} == {
        "workflow_call-choice",
        "workflow_call-environment",
        "workflow_call-boolean-default-maybe",
        "workflow_call-number-default-abc",
    }
    previous = ROOT / "artifacts/research/2026-12-18/workflow-pairs"
    archived = json.loads((previous / "review.json").read_bytes())
    folder = ROOT / "artifacts/research/2026-12-21/workflow-pairs"
    review = json.loads((folder / "review.json").read_bytes())
    assert review["previous_review_sha256"] == hashlib.sha256((previous / "review.json").read_bytes()).hexdigest()
    for source in (controls.SKILL, PATH):
        key = source.relative_to(ROOT).as_posix()
        assert review["source_sha256"][key] == hashlib.sha256(source.read_bytes()).hexdigest()
    skill_path = controls.SKILL.relative_to(ROOT).as_posix()
    assert record["overlay_sha256"] == archived["prior_sha256"][skill_path]
    assert record["controls_sha256"] == archived["prior_sha256"][PATH.relative_to(ROOT).as_posix()]
    runs = []
    for system in ("windows", "linux"):
        path = folder / f"{system}.json"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == review["artifacts"][path.name]
        earlier = previous / path.name
        assert hashlib.sha256(earlier.read_bytes()).hexdigest() == archived["artifacts"][path.name]
        old = json.loads(earlier.read_bytes())
        assert old["skill_sha256"] == archived["source_sha256"][skill_path]
        current = json.loads(path.read_bytes())
        assert current == {**old, "skill_sha256": review["source_sha256"][skill_path]}
        assert current["platform"].lower() == system
        assert current["skill_sha256"] == hashlib.sha256(controls.SKILL.read_bytes()).hexdigest()
        assert current["template_sha256"] == record["source_template_sha256"]
        assert current["actionlint_version"] == controls.VERSION
        assert current["actionlint_executable_sha256"] == record["runs"][system]["actionlint_executable_sha256"]
        assert [{k: row[k] for k in ("case", "input_sha256", "exit_code")} for row in current["cases"]] == windows
        runs.append((current["cases"], current["caller_pairs"], current["undetected_type_mismatches"]))
    assert runs[0] == runs[1]
    _, pairs, misses = runs[0]
    assert len(pairs) == 9
    assert {row["case"] for row in pairs if row["exit_code"] == 0} == {
        "literal",
        "optional",
        "typed-expression",
        "maintained-pair",
    }
    assert {row["case"] for row in pairs if row["exit_code"] == 1} == {
        "missing",
        "unknown",
        "wrong-literal",
        "wrong-expression",
        "wrong-boolean",
    }
    assert len(misses) == 2 and {row["case"] for row in misses} == {"string-to-boolean", "number-to-boolean"}
    assert all(row["exit_code"] == 0 and not row["diagnostics"] for row in misses)
    for row in pairs + misses:
        assert set(row["files"]) == {".github/workflows/caller.yml", ".github/workflows/reusable.yml"}
        assert len(row["diagnostics"]) == row["exit_code"]


@pytest.mark.parametrize("fault", ["wrong-file", "multiple", "other-kind", "crash", "warning", "unrelated"])
def test_negative_control_requires_one_relevant_diagnostic(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    def lint(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        error = {
            "message": "unrelated" if fault == "unrelated" else 'input "n" is required',
            "filepath": "callee.yml" if fault == "wrong-file" else "caller.yml",
            "kind": "syntax-check" if fault == "other-kind" else "workflow-call",
        }
        output = json.dumps([error] * (2 if fault == "multiple" else 1))
        return subprocess.CompletedProcess(
            args, 2 if fault == "crash" else 1, output, "warning" if fault == "warning" else ""
        )

    monkeypatch.setattr(controls.subprocess, "run", lint)
    with pytest.raises(ValueError, match="missing:"):
        controls.check_case(
            tmp_path / "actionlint",
            tmp_path,
            "missing",
            {"caller.yml": "on: push\n"},
            ("workflow-call", 'input "n" is required'),
        )
