"""Independent checks for bounded lookups, adaptive requests and contamination across conditions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import _muse_pair as paired
import muse_navigation as study
import pytest
from _swebench_editor import WINDOW, prompt, select
from _swebench_navigation import lookup, navigate, navigation_prompt
from _trial_transcript import strict_json

TREE = {
    "src/A.php": "entry original\n",
    "src/B.php": "function alpha() {}\n",
    "src/C.php": "function beta() {}\n",
}


def test_declarations_before_references_and_interleaved_hits() -> None:
    files = {
        "src/D.php": "alpha();\n",
        "src/A.php": "alpha();\nalpha();\n",
        "src/B.php": "alpha();\nfunction alpha() {}\n",
        "src/C.php": "alpha();\n",
    }
    hits, stats = lookup(b"FIND alpha\nREAD src/D.php 1\nFIND alpha\nFIND Alpha\nFIND alp", files)
    assert hits == (("src/B.php", 0), ("src/D.php", 0), ("src/A.php", 0), ("src/C.php", 0))
    assert stats == {"requested": 5, "recognized": 5, "matched": 3, "requested_windows": 4}
    assert lookup(b"FIND alpha", dict(reversed(files.items())))[0] == (hits[0], hits[2], hits[3])


def test_line_numbers_are_original_and_contiguous_regions_merge() -> None:
    prefix = "first\n" * WINDOW
    body = prefix + "target\n" + "middle\n" * (WINDOW - 1) + "last\n"
    path = "src/A.php"
    files = {path: body}
    assert f"{path} line {WINDOW + 1} ---\ntarget\n" in navigation_prompt("target", files)
    answer = f"READ {path} {WINDOW + 1}".encode()
    assert lookup(answer, files)[0] == ((path, WINDOW), (path, 2 * WINDOW), (path, 0))
    assert navigate("target", files, answer)[0] == {path: [body]}
    assert not lookup(f"READ {path} {2 * WINDOW + 2}".encode(), files)[0]


def test_unsupported_text_is_inert_and_cannot_expand_budget() -> None:
    raw = b"READ ../host 1\nFIND .*\nREAD src/B.php 0\nFIND x y\nREAD src/B.php 10\nother\nFIND alpha"
    selected, stats = navigate("entry", TREE, raw)
    assert stats["requested"] == 7 and stats["recognized"] == 1 and not stats["matched"]
    assert selected == select("entry", TREE) == navigate("entry", TREE, b"")[0]
    with pytest.raises(ValueError, match="Excessive"):
        lookup(b"x" * 65537, TREE)


def test_cohort_is_disjoint_and_inputs_are_bound() -> None:
    cases = strict_json(paired.pinned(study.publisher.NAVIGATION_REPORT, study.REPORT_SHA256))["cases"]
    plans = strict_json(study.MANIFEST.read_bytes())
    assert tuple(cases) == tuple(plans) == study.publisher.NAVIGATION_CASES
    assert len(set(plans.values())) == 7 and not set(plans).intersection(study.publisher.CASES)
    assert paired.pinned(study.GUIDE, study.GUIDE_SHA256)
    for case in cases.values():
        observed = case["observed"]
        assert not observed["holds"]
        assert not observed["unchanged"]["resolved"] and observed["reference"]["resolved"]
        assert observed["reference"]["executed"] == case["inputs"]["fail_to_pass"] + case["inputs"]["pass_to_pass"]


def record(root: Path, assignment: study.Assignment, i: int, reply: str) -> None:
    settings = assignment.plan["options"]
    if i == 0:
        probe = {**settings, "messages": [{"role": "user", "content": "Reply with the single word READY."}]}
        body = json.dumps(probe, separators=(",", ":")).encode()
    else:
        body = (root / f"paired/{i:03}.request.json").read_bytes()
    attempt = {
        "run_id": "trial",
        "position": i,
        "profile_revision": "fixed",
        "plan_sha256": paired.sha256(paired.encode(assignment.plan)),
        "request_sha256": paired.sha256(body),
        "start": f"2026-01-02T00:00:0{i}+00:00",
    }
    response = {
        "id": f"r{i}",
        "model": "example",
        "choices": [{"message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}],
        "timings": {"cache_n": 1, "prompt_n": 2, "predicted_n": 4},
        "usage": {
            "prompt_tokens": 3,
            "completion_tokens": 4,
            "total_tokens": 7,
            "prompt_tokens_details": {"cached_tokens": 1},
        },
    }
    meta = {
        **attempt,
        "end": f"2026-01-02T00:00:0{i}.1+00:00",
        "elapsed_ms": 100,
        "resolved": "example",
        "response_sha256": paired.sha256(paired.encode(response)),
    }
    for kind, data in [("attempt", attempt), ("meta", meta), ("response", response)]:
        (root / f"{i:03}.{kind}.json").write_bytes(paired.encode(data))


@pytest.fixture(params=[0, 1])
def assignment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> study.Assignment:
    monkeypatch.setattr(paired, "MODEL_SHA256", paired.sha256(b"example"))
    key = study.publisher.NAVIGATION_CASES[request.param]
    case = strict_json(study.publisher.NAVIGATION_REPORT.read_bytes())["cases"][key]
    monkeypatch.setattr(study.repair, "project_issue", lambda *_: "entry")
    monkeypatch.setattr(study, "sources", lambda *_: TREE)
    item = study.build(key, {**case, "source_count": len(TREE)}, tmp_path, tmp_path, "example")
    assert item.plan["schedule"][0]["condition"] == paired.ARMS[request.param]
    item.save(tmp_path / "paired")
    record(tmp_path, item, 0, "READY")
    return item


def test_adaptive_replay_is_arm_local_in_both_orders(assignment: study.Assignment, tmp_path: Path) -> None:
    directory = tmp_path / "paired"
    for i, slot in enumerate(assignment.plan["schedule"], 1):
        guided = slot["condition"] == "collection"
        marker = "FIND beta" if guided else "FIND alpha"
        expected = assignment.preview
        if i % 2 == 0:
            digest = assignment.advance(directory, tmp_path, i)["request_sha256"]
            with pytest.raises(FileExistsError):
                assignment.advance(directory, tmp_path, i)
            path = "src/C.php" if guided else "src/B.php"
            expected = prompt("entry", {p: [TREE[p]] for p in (path, "src/A.php")})
        else:
            digest = slot["request_sha256"]
        raw = paired.pinned(directory / f"{i:03}.request.json", digest)
        if guided:
            expected = assignment.guide + "\n\n" + expected
        assert strict_json(raw) == {**paired.options("example"), "messages": [{"role": "user", "content": expected}]}
        record(tmp_path, assignment, i, marker + "\nnever forward this" if i % 2 else "private edit")
    replies, audit = study.repair.serial(directory, tmp_path, assignment.plan, 4, assignment.body)
    assert replies[1::2] == [b"private edit", b"private edit"]
    assert len(audit["usage"]) == 4 and not audit["server_reset_verified"]


@pytest.mark.parametrize("failure", ["wrong_answer", "extra_record", "wrong_request", "duplicate_id", "wrong_plan"])
def test_failed_prefix_cannot_produce_an_edit(assignment: study.Assignment, tmp_path: Path, failure: str) -> None:
    folder = tmp_path / "paired"
    record(tmp_path, assignment, 1, "FIND alpha")
    if failure == "wrong_answer":
        (tmp_path / "001.response.json").write_bytes(b"{}")
    elif failure == "extra_record":
        (tmp_path / "003.attempt.json").touch()
    elif failure == "wrong_request":
        (folder / "001.request.json").write_bytes((folder / "003.request.json").read_bytes())
    elif failure == "wrong_plan":
        (folder / "plan.json").write_bytes(b"{}")
    else:
        path = tmp_path / "001.response.json"
        path.write_bytes(paired.encode({**strict_json(path.read_bytes()), "id": "r0"}))
        meta = tmp_path / "001.meta.json"
        data: dict[str, Any] = strict_json(meta.read_bytes())
        data["response_sha256"] = paired.sha256(path.read_bytes())
        meta.write_bytes(paired.encode(data))
    with pytest.raises(ValueError):
        assignment.advance(folder, tmp_path, 2)
    assert not (folder / "002.request.json").exists()
