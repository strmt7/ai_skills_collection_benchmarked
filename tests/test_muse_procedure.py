"""Exercise the delivery study with public receipts and synthetic, non-scored messages."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import _muse_pair as paired
import muse_procedure as study
import pytest
from _muse_installed import Guide
from _muse_pair import encode, sha256
from muse_window_records import MODEL


def test_rejected_reference_remains_visible() -> None:
    records = json.loads(paired.pinned(study.CONTROLS, study.CONTROLS_SHA256))
    assigned = study.allocation()["assignments"]
    ids = [*assigned["humaneval"], *assigned["mbpp"]]
    failed = [ids[r["position"] - 1] for r in records[::2] if r["base"] != "pass" or r["plus"] != "pass"]
    assert failed == ["HumanEval/32"]
    assert len(records) == 2 * len(ids) == 96
    assert all(r["case"] == "empty" and r["base"] == r["plus"] == "fail" for r in records[1::2])


def test_projection_keeps_prerequisites_and_rejects_source_or_action_drift(monkeypatch: pytest.MonkeyPatch) -> None:
    data = study.allocation()
    wrapper = "Wrapper and permissions"
    section = "Title and limits\n\n## Text (`reason-from-spec`)\n\nProcedure and checks.\n"
    body = section + "\n## Trace the contract\n\nOther work.\n"
    rule = {"reason-from-spec": ["read-prompt"]}
    monkeypatch.setattr(study.package_skills, "assemble", lambda *args, **kw: None)

    def install(package: Path, installed: Path) -> None:
        folder = installed / "included/improved/skills/example/references"
        folder.mkdir(parents=True)
        (folder / "actions.json").write_bytes(encode(rule))

    monkeypatch.setattr(study.package_skills, "extract", install)
    monkeypatch.setattr(study, "guides", lambda *args: {"example": Guide("example", "", wrapper, body)})
    expected = {
        key: f"Installed entrypoint\n{wrapper}\nLinked instructions\n{text}\n"
        for key, text in (("whole", body), ("procedure", section))
    }
    data["variants"] = {k: dict(bytes=len(t.encode()), delivery_sha256=sha256(t.encode())) for k, t in expected.items()}
    assert study.deliveries(data) == expected
    rule["reason-from-spec"].append("read-code")
    with pytest.raises(ValueError, match="prerequisites"):
        study.deliveries(data)
    rule["reason-from-spec"].pop()
    body = body.replace("limits", "limits changed")
    with pytest.raises(ValueError, match="installed instructions"):
        study.deliveries(data)


@pytest.fixture
def example(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    allocation = study.allocation()
    prompts = allocation["assignments"]["mbpp"]
    controls = json.loads(study.CONTROLS.read_bytes())
    rows = []
    for key, record in zip(prompts, controls[48::2], strict=True):
        prompt = f"Standalone task {key}"
        prompts[key] = sha256(prompt.encode())
        rows.append(
            dict(
                task_id=key,
                prompt=prompt,
                base_input=[None] * record["cases"]["base"],
                plus_input=[None] * record["cases"]["plus"],
                canonical_solution="private reference",
            )
        )
    monkeypatch.setattr(paired, "MODEL_SHA256", sha256(MODEL.encode()))
    monkeypatch.setattr(study, "allocation", lambda: allocation)
    monkeypatch.setattr(study, "deliveries", lambda data: dict(whole="Full text", procedure="Prompt only"))
    monkeypatch.setattr(study.grader, "check_grader", lambda *args: None)
    monkeypatch.setattr(study.evaluator, "publisher_rows", lambda *args: rows)
    return rows


def test_identity_and_balance_on_every_request(tmp_path: Path, example: list[dict[str, Any]]) -> None:
    blocks, tasks = study.prepare(tmp_path, MODEL)
    assert list(tasks.values()) == example
    assert list(blocks) == [f"{i:02}" for i in range(1, 7)]
    expected = {"whole": "Full text", "procedure": "Prompt only"}
    counts: Counter[bytes] = Counter()
    seen: set[str] = set()
    for block, (plan, bodies) in blocks.items():
        first = plan["schedule"][:8]
        assert len(bodies) == len(plan["schedule"]) == 16
        variants = [s["variant"] for s in first[::2]]
        assert variants == (
            ["whole", "procedure", "procedure", "whole"]
            if int(block) % 2
            else ["procedure", "whole", "whole", "procedure"]
        )
        assert [s["condition"] for s in first[::2]] == ["default", "default", "collection", "collection"]
        keys = {s["task_id"] for s in first}
        assert len(keys) == 4 and seen.isdisjoint(keys)
        seen.update(keys)
        assert bodies[8:] == [bodies[i ^ 1] for i in range(8)]
        for n, (slot, body) in enumerate(zip(plan["schedule"], bodies, strict=True), 1):
            counts[body] += 1
            index = 2 * (slot["match"] - 1) + int(slot["variant"] == "procedure")
            assert slot["task_id"] == example[index]["task_id"]
            assert slot["position"] == n and slot["request_sha256"] == sha256(body)
            assert slot["condition"] in ("default", "collection")
            prefix = "" if slot["condition"] == "default" else expected[slot["variant"]] + "\n\n"
            content = prefix + study.coding.PREFIX + example[index]["prompt"]
            assert json.loads(body) == {**paired.options(MODEL), "messages": [{"role": "user", "content": content}]}
    assert seen == set(tasks)
    assert counts and set(counts.values()) == {2} and len(counts) == 48


@pytest.mark.parametrize("change", ["bad_reference", "bad_empty", "missing", "repeated", "moved", "counts"])
def test_failed_or_misplaced_controls_block_planning(change: str, example: list[dict[str, Any]]) -> None:
    records = json.loads(study.CONTROLS.read_bytes())
    if change == "bad_reference":
        records[48]["plus"] = "fail"
    elif change == "bad_empty":
        records[-1]["base"] = "pass"
    elif change == "missing":
        records.pop()
    elif change == "repeated":
        records[-1]["receipt"] = records[0]["receipt"]
    elif change == "moved":
        records[-2:] = records[-2:][::-1]
    else:
        for record in records[-2:]:
            record["cases"]["plus"] += 1
    with pytest.raises(ValueError):
        study.verify_controls(study.allocation(), records, {row["task_id"]: row for row in example})


def test_plan_is_private_and_replay_detects_drift(
    tmp_path: Path, example: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    deployment = tmp_path / "model"
    deployment.write_bytes(MODEL.encode())
    output = tmp_path / "private"
    args = ["--model-file", str(deployment), "--evalplus", str(tmp_path), "--json"]
    blocks, _ = study.prepare(tmp_path, MODEL)
    digest = sha256(encode(study.manifest(blocks)))
    assert digest != study.STUDY_SHA256
    assert study.main([*args, "--output", str(output)]) == 1
    assert not output.exists()
    monkeypatch.setattr(study, "STUDY_SHA256", digest)
    assert study.main([*args, "--output", str(study.coding.ROOT / "private-plan")]) == 1
    assert study.main([*args, "--output", str(output)]) == 0
    assert study.main([*args, "--output", str(output)]) == 1
    check = [*args, "--check", str(output)]
    assert study.main(check) == 0
    (output / "06/016.request.json").write_bytes(b"{}")
    assert study.main(check) == 1
    example[0]["prompt"] += "changed"
    assert study.main(args) == 1
    report = capsys.readouterr().out
    assert str(tmp_path) not in report and MODEL not in report and "Standalone task" not in report
    assert [json.loads(row)["ok"] for row in report.splitlines()] == [False, False, True, False, True, False, False]
