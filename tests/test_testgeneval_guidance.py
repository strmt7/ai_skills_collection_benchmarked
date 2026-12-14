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
    for row, compiled in zip(report["studies"], (12, 10), strict=True):
        files = list(row["diagnostics"].values())
        assert len(files) == 16
        assert sum(file["file_compiles"] for file in files) == compiled
        assert all(file["intact_file_execution"] is None for file in files)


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
        (("blocks", 0, "attempts", "B0", "model", "prediction_sha256"), "prediction digest"),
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


@pytest.mark.parametrize(
    ("text", "source", "closed", "valid"),
    [
        ("no code", "compilation error", False, False),
        ("```python\nif (\n```", "\nif (\n", True, False),
        ("```\nvalue = 1", "\nvalue = 1", False, True),
        ("```python\nraise RuntimeError\n```\n```\nif (", "\nraise RuntimeError\n", True, True),
    ],
)
def test_whole_prediction_is_checked_without_execution(text, source, closed, valid):
    result = audit.inspect_prediction(text, audit.digest(source.encode()))
    assert result["file_compiles"] is valid
    assert (result["syntax_error_line"] is None) is valid
    assert result["intact_file_execution"] is None
    assert result["closed_fence"] is closed


def test_reject_oversized_source_before_compilation():
    source = "x" * (128 * 1024 + 1)
    with pytest.raises(ValueError, match="Oversized prediction"):
        audit.inspect_prediction("```" + source, audit.digest(source.encode()))


def _session(status: str, code: int) -> bytes:
    count = "0 items / 1 error" if status == "ERROR" else "1 item"
    return (
        "[runner] Command: coverage run -m pytest test_example.py\n"
        "=== test session starts ===\n"
        f"collected {count}\n"
        "=== short test summary info ===\n"
        f"{status} test_example.py::test_example\n"
        f"[runner] Return Code: {code}\n"
    ).encode()


def test_filtering_separates_file_execution_collection_and_failed_assertions():
    passing = _session("PASSED", 0)
    failed = _session("FAILED", 1)
    error = _session("ERROR", 2)
    rebuilt = b">>>>> Tests configfull pred\n" + passing + b">>>>> All Tests Passed\n"
    native = {"tests_passed": True, "unfiltered_tests_passed": False}
    assert audit.inspect_sessions(passing + failed + error + rebuilt, native) == {
        "isolated_passed": 1,
        "isolated_failed": 1,
        "isolated_errors": 1,
        "rebuilt_items": 1,
    }
    with pytest.raises(ValueError, match="isolated verdict"):
        audit.inspect_sessions(passing + rebuilt, native)
    assert audit.inspect_sessions(passing + rebuilt, dict.fromkeys(native, True))["isolated_passed"] == 1
    empty = b">>>>> Tests configfull pred\n>>>>> Some Tests Failed\n"
    assert audit.inspect_sessions(error + empty, dict.fromkeys(native, False))["rebuilt_items"] is None


@pytest.mark.parametrize(
    ("before", "after", "error"),
    [
        (b"Return Code: 0", b"Return Code: 1", "pytest exit"),
        (b"collected 1 item", b"collected 2 items", "collection count"),
        (b"PASSED ", b"SKIPPED ", "pytest exit"),
        (b"test session starts", b"test session missing", "invocation count"),
        (b"Return Code: 0", b"", "Missing pytest exit"),
        (b"Return Code: 0", b"Return Code: 3", "Unexpected pytest exit"),
        (b"All Tests Passed", b"", "filtered verdict"),
    ],
)
def test_reject_incomplete_or_conflicting_sessions(before, after, error):
    one = _session("PASSED", 0)
    log = one + b">>>>> Tests configfull pred\n" + one + b">>>>> All Tests Passed\n"
    with pytest.raises(ValueError, match=error):
        audit.inspect_sessions(log.replace(before, after, 1), {"tests_passed": True, "unfiltered_tests_passed": True})


def test_reject_conflicting_publisher_markers():
    log = b">>>>> Tests config full\n>>>>> Unfiltered Tests Failed\n>>>>> Unfiltered Tests Passed\n"
    with pytest.raises(ValueError, match="conflicting publisher verdict"):
        audit.check_log(log, {}, {})
