"""Independent controls for the four-condition TestGenEval comparisons."""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import pytest
import validate_testgeneval_guidance as audit


def block(candidate: bool | None, default: bool, reference: bool, maintained: bool | None = False) -> dict:
    outcomes = (default, reference, maintained, candidate)
    return {
        "attempts": {
            arm: {"model": None, "native": {"unfiltered_tests_passed": value} if value is not None else None}
            for arm, value in zip(audit.ARMS, outcomes, strict=True)
        }
    }


def test_advancement_requires_wins_against_both_and_zero_losses() -> None:
    first = block(True, False, True)
    second = block(True, True, False)
    advance = "candidate_met_scope_advancement_rule"
    assert not audit.summarize([first])[advance]
    assert audit.summarize([first, second])[advance]
    assert not audit.summarize([first, second, block(False, False, True)])[advance]
    assert not audit.summarize([first, second, block(True, False, False, None)])[advance]
    assert not audit.summarize([])[advance]


def test_pairs_do_not_treat_missing_as_failure() -> None:
    outcomes = audit.paired([True, False, True, False, None, False], [False, True, True, False, False, None])
    assert outcomes == {
        "matched": 4,
        "missing": 2,
        "candidate_wins": 1,
        "candidate_losses": 1,
        "both_pass": 1,
        "both_fail": 1,
    }
    with pytest.raises(ValueError, match="shorter"):
        audit.paired([False], [])


def test_archive_rejects_unclaimed_or_corrupt_bytes(tmp_path: Path) -> None:
    with zipfile.ZipFile(tmp_path / "native-evidence.zip", "w") as archive:
        archive.writestr("a", b"actual")
    with pytest.raises(ValueError, match="roster"):
        audit.evidence(tmp_path, {"member_sha256": {}})
    with pytest.raises(ValueError, match="Inconsistent a"):
        audit.evidence(tmp_path, {"member_sha256": {"a": audit.digest(b"different")}})


def test_native_coverage_sentinel_and_unfiltered_verdict() -> None:
    log = b">>>>> Tests config full\n>>>>> Unfiltered Tests Failed\n"
    native = {
        "tests_passed": False,
        "unfiltered_tests_passed": False,
        "unfiltered_tests_compiled": True,
        "coverage": -1,
        "mutation_num": -1,
        "mutation_score": -1,
    }
    summary = {"full_unfiltered_pass_at_1": False, "full_av_coverage": 0}
    audit.check_log(log, native, summary)
    with pytest.raises(ValueError, match="logged coverage"):
        audit.check_log(log, {**native, "coverage": 0}, summary)
    with pytest.raises(ValueError, match="unfiltered verdict"):
        audit.check_log(log, {**native, "unfiltered_tests_passed": 0}, summary)
    with pytest.raises(ValueError, match="unfiltered verdict"):
        audit.check_log(log.replace(b"Failed", b"Passed"), native, summary)


def test_checked_in_comparisons(capsys: pytest.CaptureFixture[str]) -> None:
    assert audit.main(["--check", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] and not report["errors"]
    assert [row["study"] for row in report["studies"]] == list(audit.STUDIES)
    assert all(row["registered_attempts"] == 16 for row in report["studies"])


@pytest.fixture
def study(tmp_path: Path) -> Path:
    source = audit.ROOT / audit.STUDIES[0]
    target = tmp_path / source.name
    shutil.copytree(source, target)
    for project in audit.FRAME:
        archive = audit.ROOT / f"testgeneval-{project}-budget-study" / "evidence.zip"
        (tmp_path / archive.parent.name).mkdir()
        for name in ("evidence.zip", "observations.json"):
            shutil.copyfile(archive.parent / name, tmp_path / archive.parent.name / name)
    return target


@pytest.mark.parametrize(
    ("path", "error"),
    [
        (("candidate_met_scope_advancement_rule",), "candidate_met_scope"),
        (("paired_unfiltered_outcomes", "B0", "candidate_wins"), "paired_unfiltered"),
        (("counts", "BC", "budget_finishes"), "counts"),
        (("blocks", 0, "attempts", "BK", "model", "metrics", "prompt_tokens"), "provider metrics"),
        (("blocks", 0, "attempts", "BR", "request_sha256"), "request"),
        (("blocks", 0, "attempts", "B0", "logs_sha256"), "log"),
        (("blocks", 0, "attempts", "BC", "native", "unfiltered_tests_passed"), "unfiltered verdict"),
        (("blocks", 0, "attempts", "BC", "task"), "attempt task"),
        (("blocks", 0, "order", 0), "serial order"),
    ],
)
def test_resealed_claims_need_matching_native_evidence(study: Path, path: tuple, error: str) -> None:
    report = study / "observations.json"
    manifest = study / "manifest.json"
    observations = json.loads(report.read_bytes())
    node = observations
    for part in path[:-1]:
        node = node[part]
    value = node[path[-1]]
    node[path[-1]] = not value if isinstance(value, bool) else value + 1 if isinstance(value, int) else "changed"
    report.write_bytes(json.dumps(observations).encode())
    metadata = json.loads(manifest.read_bytes())
    metadata["observations_sha256"] = audit.digest(report.read_bytes())
    manifest.write_bytes(json.dumps(metadata).encode())
    with pytest.raises(ValueError, match=error):
        audit.check_study(study)


def test_cli_reports_all_unavailable_studies(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    assert audit.main(["--check", "--json"]) == 1
    assert len(json.loads(capsys.readouterr().out)["errors"]) == len(audit.STUDIES)
