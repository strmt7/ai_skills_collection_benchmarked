"""Keep native TestEval and actual pytest outcomes separately verifiable."""

import copy
import json

import pytest
import validate_testeval_calibration as calibration


def test_published_calibration_preserves_the_disagreement() -> None:
    assert calibration.main(["--check"]) == 0
    result = json.loads((calibration.DEFAULT / "result.json").read_bytes())
    assert result["composite_score"] is None
    assert result["model_attempts"] == 0
    correct = result["cases"]["correct_assertion"]
    incorrect = result["cases"]["incorrect_assertion"]
    no_call = result["cases"]["no_call"]
    assert correct["native_metrics"] == incorrect["native_metrics"]
    assert correct["native_metrics"]["line_coverage"] > 0
    assert correct["independent_pytest"]["passed"] == 1
    assert incorrect["independent_pytest"]["failures"] == 1
    assert no_call["independent_pytest"]["passed"] == 1
    assert no_call["native_metrics"]["line_coverage"] == no_call["native_metrics"]["branch_coverage"] == 0


@pytest.mark.parametrize(
    "suffix",
    [
        b"",
        b"Average Line Coverage: nan, Average Branch Coverage: 0.5\n",
        b"Average Line Coverage: 0.5, Average Branch Coverage: 1.2\n",
        b"Average Line Coverage: 0.5, Average Branch Coverage: 0.5\n" * 2,
    ],
)
def test_rejects_incomplete_or_incompatible_metric_reports(suffix: bytes) -> None:
    with pytest.raises(ValueError, match="metric"):
        calibration.publisher_metrics(b"Syntax Correctness: 1.0\nExecutable Correctness: 1.0\n" + suffix)


def test_rejects_disagreeing_exit_and_collected_cases() -> None:
    raw = (
        b'<testsuite tests="1" failures="1" errors="0" skipped="0">'
        b'<testcase classname="generated" name="test_output"><failure/></testcase></testsuite>'
    )
    with pytest.raises(ValueError, match="exit disagrees"):
        calibration.independent_pytest(raw, b"0", ["generated::test_output"])
    with pytest.raises(ValueError, match="different case set"):
        calibration.independent_pytest(raw, b"1", ["generated::test_other"])


@pytest.mark.parametrize(
    ("outcome", "failures", "message"),
    [
        ("<failure>[XPASS(strict)]</failure>", 1, "unexpected pass"),
        ('<properties><property name="testeval.non_strict_xpass" value="1"/></properties>', 0, "unexpected pass"),
        ('<properties><property name="testeval.non_strict_xpass" value="0"/></properties>', 0, "unexpected pass"),
        (
            '<properties><property name="testeval.non_strict_xpass" value="1"/></properties><failure/>',
            1,
            "unexpected pass",
        ),
        ("<failed/>", 0, "Unsupported"),
        ("<system-out><failure/></system-out>", 0, "misplaced"),
    ],
)
def test_rejects_ambiguous_calibration_outcomes(outcome: str, failures: int, message: str) -> None:
    raw = (
        f'<testsuite tests="1" failures="{failures}" errors="0" skipped="0">'
        f'<testcase classname="generated" name="test_output">{outcome}</testcase></testsuite>'
    )
    with pytest.raises(ValueError, match=message):
        calibration.independent_pytest(raw.encode(), str(failures).encode(), ["generated::test_output"])


@pytest.mark.parametrize("markers", [(), ("failed",), ("passed", "passed"), ("unknown",)])
def test_instrumented_pass_requires_one_consistent_observation(markers):
    properties = "".join(f'<property name="testeval.call" value="{value}"/>' for value in markers)
    report = (
        '<testsuite tests="1" failures="0" errors="0" skipped="0">'
        f'<testcase classname="suite" name="one"><properties>{properties}</properties></testcase></testsuite>'
    )
    with pytest.raises(ValueError, match="pytest call outcome"):
        calibration.ordered_pytest_report(report.encode(), b"0", require_plugin=True)


@pytest.mark.parametrize(
    ("event", "call", "kind", "status"),
    [
        ("", "passed", "passed", 0),
        ("", "xpass", "xpass", 0),
        ("<failure/>", "failed", "failure", 1),
        ("<failure>[XPASS(strict)] reason</failure>", "failed", "strict_xpass", 1),
        ("<error/>", None, "error", 1),
        ("<error/>", "passed", "error", 1),
        ('<skipped type="pytest.skip"/>', None, "skipped", 0),
        ('<skipped type="pytest.skip"/>', "skipped", "skipped", 0),
        ('<skipped type="pytest.xfail"/>', "skipped", "xfail", 0),
    ],
)
def test_case_report_preserves_the_native_outcome_and_call_phase(event, call, kind, status):
    marker = f'<properties><property name="testeval.call" value="{call}"/></properties>' if call else ""
    xml = (
        f'<testsuite tests="1" failures="{int(event.startswith("<failure"))}" '
        f'errors="{int(event.startswith("<error"))}" skipped="{int(event.startswith("<skipped"))}">'
        f'<testcase classname="mod.Suite" name="test_read[a::b]">{marker}{event}</testcase></testsuite>'
    ).encode()
    code = str(status).encode()
    counts, cases = calibration.pytest_case_report(xml, code, require_plugin=True)
    assert cases == (calibration.PytestCase(("mod.Suite", "test_read[a::b]"), kind, call),)
    assert calibration.ordered_pytest_report(xml, code, require_plugin=True) == (
        counts,
        ("mod.Suite::test_read[a::b]",),
    )


def test_reconciles_optional_totals_and_preserves_ordinary_failures() -> None:
    raw = (
        b'<testsuites tests="1"><testsuite tests="1" failures="1" errors="0" skipped="0">'
        b'<testcase classname="generated" name="test_output"><failure message="assert False"/>'
        b"<system-out>[XPASS(strict)] pending</system-out></testcase></testsuite></testsuites>"
    )
    counts = calibration.independent_pytest(raw, b"1", ["generated::test_output"])
    assert counts["failures"] == 1
    with pytest.raises(ValueError, match="totals"):
        calibration.pytest_report(raw.replace(b'tests="1"', b'tests="2"', 1), b"1")


def test_rejects_edited_or_replaced_receipt() -> None:
    manifest = json.loads((calibration.DEFAULT / "manifest.json").read_bytes())
    modified = copy.deepcopy(manifest)
    modified["cases"]["correct_assertion"]["publisher_stdout"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Evidence bytes changed"):
        calibration.inspect(calibration.DEFAULT, modified)


def test_rejects_nested_case_absent_from_suite_count() -> None:
    raw = (
        b'<testsuite tests="1" failures="0" errors="0" skipped="0">'
        b'<testcase classname="generated" name="test_output"/>'
        b'<testsuite><testcase classname="x" name="unreported"/></testsuite></testsuite>'
    )
    with pytest.raises(ValueError, match="different case set"):
        calibration.independent_pytest(raw, b"0", ["generated::test_output"])


def test_published_controls_preserve_task_and_runner_disagreements() -> None:
    directory = calibration.DEFAULT.with_name("testeval-public-controls")
    assert calibration.main(["--directory", str(directory), "--check"]) == 0
    result = json.loads((directory / "result.json").read_bytes())
    cases = result["cases"]
    assert result["model_attempts"] == 0
    assert result["composite_score"] is None
    assert len(cases) == 15
    for task in (1805, 2850, 685):
        matching = cases[f"task-{task}-matching"]
        mismatching = cases[f"task-{task}-mismatching"]
        portable = cases[f"task-{task}-matching-portable-shape"]
        no_call = cases[f"task-{task}-no-call"]
        assert matching["native_metrics"] == mismatching["native_metrics"]
        assert matching["native_metrics"]["line_coverage"] > 0
        assert matching["independent_pytest"]["passed"] == portable["independent_pytest"]["passed"] == 1
        assert mismatching["independent_pytest"]["failures"] == 1
        assert portable["native_metrics"] == no_call["native_metrics"]
        assert portable["native_metrics"]["executable_correctness"] == 0


def test_rejects_a_mismatched_native_stream_in_an_intact_archive() -> None:
    directory = calibration.DEFAULT.with_name("testeval-public-controls")
    manifest = json.loads((directory / "manifest.json").read_bytes())
    manifest["cases"]["task-1805-matching"]["publisher_stdout"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Evidence bytes changed"):
        calibration.inspect(directory, manifest)
