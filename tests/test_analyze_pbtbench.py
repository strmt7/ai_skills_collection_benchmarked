"""Independent arithmetic and invalid-input controls. No task or trajectory contents."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import analyze_pbtbench as bench
import pytest

FRAME = {"small": ("pair", 1), "large": ("pair", 4), "third": ("marshmallow", 3)}


def _packet() -> dict[str, Any]:
    detected = {"small": [1], "large": [], "third": [2]}
    rows: list[dict[str, Any]] = []
    for arm in ("ordinary", "karpathy", "maintained"):
        for problem in FRAME:
            for run in (1, 2, 3):
                ids = detected[problem] if arm != "ordinary" else ([1, 2, 3, 4] if problem == "large" else [])
                rows.append(
                    dict(
                        problem=problem,
                        run=run,
                        arm=arm,
                        detected=list(ids),
                        status="scored",
                        receipt_sha256=hashlib.sha256(f"{arm}-{problem}-{run}".encode()).hexdigest(),
                    )
                )
    return {"protocol_sha256": "a" * 64, "frame_sha256": bench.FRAME_DIGEST, "observations": rows}


def test_canonical_denominators_and_order(tmp_path: Path) -> None:
    frame = bench.read_frame(bench.FRAME)
    assert len(frame) == 100
    assert len({lib for lib, _ in frame.values()}) == 40
    assert sum(n for _, n in frame.values()) == 365
    assert [n for lib, n in frame.values() if lib == "marshmallow"] == [4] * 4
    path = tmp_path / "frame.json"
    changed = json.loads(bench.FRAME.read_bytes())
    changed["problems"].reverse()
    path.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ValueError, match="digest"):
        bench.read_frame(path)


def test_paired_recall_weights_problems_equally_and_keeps_repeated_runs_together() -> None:
    packet = _packet()
    result = bench.analyze(FRAME, packet)
    full = result["cohorts"]["canonical"]
    # One out of one, zero out of four and one out of three. Pooling
    # faults instead of averaging problems would give 2/8, not 4/9.
    assert full["mean_recall"] == {"ordinary": 1 / 3, "karpathy": 4 / 9, "maintained": 4 / 9}
    delta = full["maintained_minus"]["ordinary"]
    assert delta["mean_delta"] == 1 / 9
    assert delta["possible_delta"] == [1 / 9] * 2
    assert delta["problem_interval_95"] == [-1, 1]
    # The first library contributes opposite differences. Moving both
    # problems together removes the extremes from the library interval.
    assert delta["library_interval_95"] == [0, 1 / 3]
    assert full["maintained_minus"]["karpathy"]["problem_interval_95"] == [0, 0]
    assert result["cohorts"]["excluding_marshmallow"]["maintained_minus"]["ordinary"]["mean_delta"] == 0
    packet["observations"].reverse()
    assert bench.analyze(FRAME, packet) == result


@pytest.mark.parametrize("reason", ["timeout", "not_run", "measurement_error", "setup_error"])
def test_missing_pairs_cannot_award_wins_or_disappear(reason: str) -> None:
    packet = _packet()
    # Only the last repeat on the third problem is missing. Other runs remain.
    packet["observations"][-1].update(status=reason, detected=None)
    result = bench.analyze(FRAME, packet)
    full = result["cohorts"]["canonical"]
    assert full["mean_recall"]["maintained"] is None
    assert result["status_counts"]["maintained"] == {reason: 1, "scored": 8}
    assert full["maintained_minus"]["ordinary"] == {"missing_pairs": 1, "possible_delta": [2 / 27, 5 / 27]}
    assert result["cohorts"]["excluding_marshmallow"]["mean_recall"]["maintained"] == 0.5


def test_equal_recall_can_hide_different_detections_on_the_same_run() -> None:
    packet = _packet()
    packet["observations"][-1]["detected"] = [3]
    cohorts = bench.analyze(FRAME, packet)["cohorts"]
    full = cohorts["canonical"]
    assert full["maintained_minus"]["karpathy"]["mean_delta"] == 0
    assert full["paired_fault_counts"]["karpathy"] == {
        "both": 5,
        "maintained_only": 1,
        "reference_only": 1,
        "neither": 17,
        "unobserved": 0,
    }
    assert cohorts["excluding_marshmallow"]["paired_fault_counts"]["karpathy"] == {
        "both": 3,
        "maintained_only": 0,
        "reference_only": 0,
        "neither": 12,
        "unobserved": 0,
    }


def test_missing_repeated_faults_are_counted_once_per_pair_and_per_reference() -> None:
    packet = _packet()
    for row in packet["observations"]:
        if row["problem"] == "large" and row["run"] == 2 and row["arm"] != "karpathy":
            row.update(status="timeout", detected=None)
        if row["problem"] == "small" and row["run"] == 3 and row["arm"] == "ordinary":
            row.update(status="not_run", detected=None)
    counts = bench.analyze(FRAME, packet)["cohorts"]["canonical"]["paired_fault_counts"]
    assert counts["ordinary"] == {
        "both": 0,
        "maintained_only": 5,
        "reference_only": 8,
        "neither": 6,
        "unobserved": 5,
    }
    assert counts["karpathy"]["unobserved"] == 4
    assert sum(counts["karpathy"].values()) == 24


def test_one_missing_reference_only_blocks_its_own_contrast() -> None:
    packet = _packet()
    packet["observations"][0].update(status="timeout", detected=None)
    estimates = bench.analyze(FRAME, packet)["cohorts"]["canonical"]["maintained_minus"]
    assert estimates["ordinary"] == {"missing_pairs": 1, "possible_delta": [0, 1 / 9]}
    assert estimates["karpathy"]["mean_delta"] == 0


@pytest.mark.parametrize(
    "change",
    [
        {"run": True},
        {"run": 0},
        {"run": 1.0},
        {"problem": "retired"},
        {"arm": "new"},
        {"detected": [1, 1]},
        {"detected": [0]},
        {"detected": [2]},
        {"detected": [True]},
        {"detected": None},
        {"detected": [1.0]},
        {"status": "timeout"},
        {"status": "skipped", "detected": None},
        {"receipt_sha256": "missing"},
        {"extra": False},
    ],
)
def test_invalid_observations_are_rejected(change: dict[str, Any]) -> None:
    packet = _packet()
    packet["observations"][0].update(change)
    with pytest.raises(ValueError):
        bench.analyze(FRAME, packet)


def test_missing_duplicate_and_reused_evidence_are_rejected() -> None:
    packet = _packet()
    rows = packet["observations"]
    original = rows.pop()
    with pytest.raises(ValueError, match="Incomplete schedule"):
        bench.analyze(FRAME, packet)
    rows.append({**rows[0], "receipt_sha256": original["receipt_sha256"]})
    with pytest.raises(ValueError, match="Duplicate assignment"):
        bench.analyze(FRAME, packet)
    rows[-1] = {**original, "receipt_sha256": rows[0]["receipt_sha256"]}
    with pytest.raises(ValueError, match="reused receipt"):
        bench.analyze(FRAME, packet)


def test_cli_separates_frame_checks_from_evidence(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert bench.main(["--check", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["scheduled"] == 900 and not result["publisher_tree_checked"] and "analysis" not in result
    path = tmp_path / "test.json"
    for flag, text in [
        ("--publisher-tree", '{"truncated": true}'),
        ("--publisher-tree", json.dumps({"sha": bench.REVISION, "truncated": False, "tree": []})),
        ("--observations", '{"observations":[],"observations":[]}'),
        ("--observations", "null"),
        ("--observations", json.dumps({**_packet(), "frame_sha256": "f" * 64})),
    ]:
        path.write_text(text, encoding="utf-8")
        assert bench.main(["--check", flag, str(path)]) == 1
        result = json.loads(capsys.readouterr().out)
        assert not result["ok"] and result["errors"] and "analysis" not in result


def test_complete_schedule_without_measurements_is_not_a_score(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    packet = _packet()
    rows: list[dict[str, Any]] = []
    for pid in bench.read_frame(bench.FRAME):
        for run in (1, 2, 3):
            for arm in ("ordinary", "karpathy", "maintained"):
                receipt = hashlib.sha256(f"{pid}-{arm}-{run}".encode()).hexdigest()
                rows.append(
                    dict(problem=pid, run=run, arm=arm, receipt_sha256=receipt, status="not_run", detected=None)
                )
    packet["observations"] = rows
    path = tmp_path / "empty-study.json"
    path.write_text(json.dumps(packet), encoding="utf-8")
    assert bench.main(["--check", "--observations", str(path)]) == 0
    result = json.loads(capsys.readouterr().out)["analysis"]
    assert result["status_counts"]["ordinary"] == {"not_run": 300}
    for counts in result["cohorts"]["canonical"]["paired_fault_counts"].values():
        assert counts["unobserved"] == sum(counts.values()) == 365 * 3
    assert result["cohorts"]["excluding_marshmallow"]["problems"] == 96
    full = result["cohorts"]["canonical"]
    assert set(full["mean_recall"].values()) == {None}
    assert full["maintained_minus"]["ordinary"] == {"missing_pairs": 300, "possible_delta": [-1, 1]}
    rows[0]["run"] = False
    rows[-1]["detected"] = []
    path.write_text(json.dumps(packet), encoding="utf-8")
    assert bench.main(["--check", "--observations", str(path)]) == 1
    errors = json.loads(capsys.readouterr().out)["errors"]
    assert "observation 1" in errors[0] and "observation 900" in errors[1]
    assert "accepted 898" in errors[2]
