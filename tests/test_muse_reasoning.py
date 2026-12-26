"""Independent controls for public math and logic development scoring."""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path
from typing import Any

import _muse_pair as paired
import muse_reasoning as r
import pytest


@pytest.mark.parametrize(
    ("text", "passed"),
    [
        ("#### -1,200", True),
        ("#### -1200", True),
        ("#### 0\n#### -1200", False),
        ("-1200", False),
        ("#### -1200.", False),
        ("####  -1200", False),
        ("", False),
    ],
)
def test_publisher_numeric_semantics(text: str, passed: bool) -> None:
    assert r.correct("GSM8K", text, "reference\n#### -1200") is passed
    with pytest.raises(ValueError):
        r.correct("GSM8K", text, "missing")


def test_exact_answer_contract() -> None:
    for name in r.NAMES[1:]:
        assert r.correct(name, " (C)\n", "(C)")
        assert not r.correct(name, "(C) or (A)", "(C)")
    with pytest.raises(ValueError):
        r.correct("unknown", "1", "1")
    with pytest.raises(ValueError):
        paired.options("other")


@pytest.fixture
def study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Namespace:
    monkeypatch.setattr(paired, "MODEL_SHA256", r.sha256(b"test"))
    groups = [
        [
            (f"{name}/{i}", f"prompt {name}/{i}", "private #### 72" if name == "GSM8K" else "(B)")
            for i in range(r.SAMPLE)
        ]
        for name in r.NAMES
    ]
    monkeypatch.setattr(r, "select", lambda _: groups)
    model = tmp_path / "model"
    model.write_bytes(b"test")
    directory = tmp_path / "plans"
    responses = tmp_path / "replies"
    responses.mkdir()
    assert r.main(["--assets", str(tmp_path), "--directory", str(directory), "freeze", "--model-file", str(model)]) == 0
    plan = (directory / "plan.json").read_bytes()
    assert b"private" not in plan
    return Namespace(directory=directory, responses=responses, assets=tmp_path, plan_sha256=r.sha256(plan))


def write_pair(study: Namespace, n: int, text: str) -> None:
    stem = f"{n:03d}"
    payload = (study.directory / f"{stem}.request.json").read_bytes()
    assert b"private" not in payload
    reply = r.encode(
        {
            "id": n,
            "model": "test",
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": text}}],
            "usage": {"prompt_tokens": 35, "completion_tokens": 12},
        }
    )
    meta = r.encode(
        {
            "position": n,
            "resolved": "test",
            "plan_sha256": study.plan_sha256,
            "request_sha256": r.sha256(payload),
            "response_sha256": r.sha256(reply),
        }
    )
    (study.responses / f"{stem}.response.json").write_bytes(reply)
    (study.responses / f"{stem}.meta.json").write_bytes(meta)


def test_paired_cost_and_rate(study: Namespace) -> None:
    report = r.replay(study)
    assert not report["complete"]
    assert report["datasets"]["GSM8K"]["metrics"]["exact"]["delta_pp"] is None
    slots = json.loads((study.directory / "plan.json").read_bytes())["schedule"]
    for row in slots:
        n = row["position"]
        text = "#### 72" if row["suite"] == "GSM8K" else "(B)"
        write_pair(study, n, text if row["condition"] == "default" else "not answered")
    report = r.replay(study)
    assert report["complete"]
    for dataset in report["datasets"].values():
        assert dataset["arms"]["default"]["prompt_tokens"] == 35 * r.SAMPLE
        assert dataset["metrics"]["exact"]["losses"] == r.SAMPLE
        assert dataset["metrics"]["exact"]["delta_pp"] == -100


@pytest.mark.parametrize("file", ["001.request.json", "001.response.json", "001.meta.json", "plan.json"])
def test_failed_replay(study: Namespace, file: str, capsys: pytest.CaptureFixture[str]) -> None:
    write_pair(study, 1, "#### 72")
    path = (study.directory if "request" in file or file == "plan.json" else study.responses) / file
    if "meta" in file:
        data: dict[str, Any] = json.loads(path.read_bytes())
        data["position"] = True
        path.write_bytes(r.encode(data))
    else:
        path.write_bytes(b"private alteration")
    assert (
        r.main(
            [
                "--directory",
                str(study.directory),
                "--assets",
                str(study.assets),
                "summarize",
                "--responses",
                str(study.responses),
                "--plan-sha256",
                study.plan_sha256,
            ]
        )
        == 1
    )
    assert "private" not in capsys.readouterr().out


def test_reject_duplicate_task(study: Namespace) -> None:
    groups = r.select(study.assets)
    groups[0][1] = groups[0][0]
    with pytest.raises(ValueError):
        r.campaign(groups, b"skill", "test")
