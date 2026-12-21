"""Exercise the rejected window experiment without redistributing any query text."""

from __future__ import annotations

import json
import runpy
import shutil
from pathlib import Path

import pytest

STUDIES = Path(__file__).resolve().parents[1] / "artifacts/research"
BASE = STUDIES / "2026-12-15/body-pair-ranking"
WINDOW = BASE.with_name("window-retrieval")


def test_window_trial_excludes_previous_requests_and_keeps_its_decision():
    study = runpy.run_path(str(WINDOW / "verify.py"))
    report, rows, reference = study["verify"](WINDOW)
    identifiers = set(rows)
    assert len(identifiers) == 4096
    assert identifiers.isdisjoint(reference["outcomes"](BASE / "hits.tsv"))
    first = STUDIES / "2026-12-14/skillret-discovery"
    for table in (first / "pilot.tsv", first / "transfer.tsv", BASE.with_name("installed-skill-search") / "hits.tsv"):
        previous = {line.split("\t")[0] for line in table.read_text("utf-8").splitlines()[1:]}
        assert identifiers.isdisjoint(previous)
    assert report["inputs"] == json.loads((first / "transfer.json").read_bytes())["protocol"]["inputs"]
    assert report["adopted"] is False
    assert [name for name, passed in report["criteria"].items() if not passed] == ["minimum_gain"]
    assert report["metrics"]["all"]["3"]["approximate_95"][0] > 0


@pytest.mark.parametrize("defect", ["duplicate", "impossible", "scope", "decision", "gate", "metric", "ordering"])
def test_window_trial_rejects_changed_evidence(tmp_path, defect):
    study = runpy.run_path(str(WINDOW / "verify.py"))
    copy = tmp_path / WINDOW.name
    copy.mkdir()
    original = tmp_path / BASE.name
    original.mkdir()
    shutil.copyfile(BASE / "verify.py", original / "verify.py")
    for name in ("hits.tsv", "verify.py", "protocol.md"):
        shutil.copyfile(WINDOW / name, copy / name)
    report = json.loads((WINDOW / "review.json").read_bytes())
    if defect in {"duplicate", "impossible"}:
        path = copy / "hits.tsv"
        rows = path.read_text("utf-8").splitlines()
        rows[-1] = rows[1] if defect == "duplicate" else rows[-1].rsplit("\t", 1)[0] + "\t1024"
        path.write_bytes(("\n".join(rows) + "\n").encode())
        report["artifacts"]["hits.tsv"] = study["sha"](path)
    elif defect == "decision":
        report["adopted"] = True
    elif defect == "gate":
        report["criteria"]["minimum_gain"] = True
    elif defect == "scope":
        report["counted_model_attempts"] = 1
    elif defect == "metric":
        report["metrics"]["multiple"]["5"]["installed"]["misses"] += 1
    else:
        report["ranking"]["output_sha256"] = "0" * 64
    (copy / "review.json").write_bytes(json.dumps(report).encode())
    with pytest.raises(ValueError):
        study["verify"](copy)
