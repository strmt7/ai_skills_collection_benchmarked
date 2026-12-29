"""Exercise the portable report comparator on real pytest output and ambiguous input."""

from __future__ import annotations

import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

COMPARATOR = (
    Path(__file__).resolve().parents[1]
    / "included/improved/skills/verification-loop-shell-status/scripts/compare_pytest.py"
)
MODULE = runpy.run_path(str(COMPARATOR))
CASE = '<testcase classname="mod" name="test_previously_collected"/>'
HIDDEN = "private-fixture-value"


def report(cases: str, *, tests=1, skipped=0, failures=0, errors=0) -> str:
    return (
        f'<testsuites><testsuite tests="{tests}" skipped="{skipped}" failures="{failures}" errors="{errors}">'
        f"{cases}</testsuite></testsuites>"
    )


def compare(tmp_path, capsys, before, after, *options):
    a, b = tmp_path / "before.xml", tmp_path / "after.xml"
    a.write_bytes(before.encode())
    b.write_bytes(after.encode())
    status = MODULE["main"]([str(a), str(b), *options])
    output = capsys.readouterr()
    assert not output.err
    return status, json.loads(output.out)


@pytest.mark.parametrize(
    "after",
    [
        "",
        report("", tests=0),
        report(CASE, tests=2),
        report(CASE, skipped=1),
        report(CASE * 2, tests=2),
        report(CASE.replace('classname="mod"', 'status="disabled"')),
        report(CASE.replace("/>", "><unknown/></testcase>")),
        report(CASE.replace("/>", "><error/><failure/></testcase>"), failures=1, errors=1),
        report(CASE.replace("/>", "><skipped/></testcase>"), skipped=1),
        report(CASE).replace("</testsuites>", "<testsuite/></testsuites>"),
        "<!DOCTYPE testsuites>" + report(CASE),
    ],
)
def test_incomplete_or_ambiguous_evidence_is_never_retained(tmp_path, capsys, after):
    status, result = compare(tmp_path, capsys, report(CASE), after)
    assert status == 2 and result["status"] == "invalid"


def test_skips_that_change_kind_or_lose_the_only_executed_case(tmp_path, capsys):
    skip = CASE.replace("/>", '><skipped type="pytest.skip"/></testcase>')
    after = report(skip.replace("pytest.skip", "pytest.xfail"), skipped=1)
    status, result = compare(tmp_path, capsys, report(skip, skipped=1), after)
    assert status == 1
    assert result["issues"] == {"new_or_changed_skip": 1, "no_reported_pass": 1}


def test_previously_failing_case_can_recover(tmp_path, capsys):
    bad = CASE.replace("/>", f"><failure>{HIDDEN}</failure></testcase>")
    status, result = compare(tmp_path, capsys, report(bad, failures=1), report(CASE))
    assert status == 0 and not result["issues"] and HIDDEN not in json.dumps(result)
    assert result["exit_codes"] is None


@pytest.mark.parametrize(
    ("before", "after", "issue"),
    [
        (1, 0, None),
        (0, 0, "baseline_exit_mismatch"),
        (2, 0, "baseline_exit_mismatch"),
        (1, 6, "unsuccessful_after_run"),
    ],
)
def test_failing_baseline_must_agree_with_exit_status(tmp_path, capsys, before, after, issue):
    bad = report(CASE.replace("/>", "><failure/></testcase>"), failures=1)
    status, result = compare(tmp_path, capsys, bad, report(CASE), "--exit-codes", str(before), str(after))
    assert status == int(issue is not None)
    assert result["exit_codes"] == [before, after]
    assert result["issues"] == ({issue: 1} if issue else {})


def test_zero_exit_does_not_clear_a_reported_error(tmp_path, capsys):
    bad = report(CASE.replace("/>", "><error/></testcase>"), errors=1)
    status, result = compare(tmp_path, capsys, report(CASE), bad, "--exit-codes", "0", "0")
    assert status == 1
    assert result["issues"] == {"error": 1, "no_reported_pass": 1, "after_exit_mismatch": 1}


def test_native_session_failure_after_passing_tests(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    monkeypatch.delenv("PYTEST_PLUGINS", raising=False)
    (tmp_path / "test_demo.py").write_text("def test_case(): assert 1 + 1 == 2\n", encoding="utf-8")
    exits, reports = [], []
    for label in ("clean", "failed"):
        if label == "failed":
            (tmp_path / "conftest.py").write_text(
                "def pytest_sessionfinish(session, exitstatus):\n    session.exitstatus = 1\n", encoding="utf-8"
            )
        xml = tmp_path / f"{label}.xml"
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-m",
                "pytest",
                "--disable-plugin-autoload",
                "-p",
                "no:cacheprovider",
                "-q",
                f"--junitxml={xml}",
                "test_demo.py",
            ],
            cwd=tmp_path,
            capture_output=True,
            timeout=30,
            check=False,
        )
        exits.append(str(proc.returncode))
        reports.append(xml.read_text(encoding="utf-8"))
    assert exits == ["0", "1"]
    status, result = compare(tmp_path, capsys, *reports, "--exit-codes", *exits)
    assert result["before"] == result["after"] == {"reported_pass": 1}
    assert status == 1 and result["issues"] == {"unsuccessful_after_run": 1}


def test_separate_class_and_name_and_bound_private_examples(tmp_path, capsys):
    first = CASE.replace("mod", "a.b").replace("test_previously_collected", "c")
    second = CASE.replace("mod", "a").replace("test_previously_collected", "b.c")
    secret = CASE.replace("test_previously_collected", HIDDEN * 40)
    before = report(first + secret, tests=2)
    status, result = compare(tmp_path, capsys, before, report(second))
    assert status == 1 and result["issues"] == {"missing": 2} and result["added"] == 1
    assert result["examples"] == [] and HIDDEN not in json.dumps(result)
    _, result = compare(tmp_path, capsys, before, report(second), "--show-cases", "1")
    assert len(result["examples"]) == 1
    _, result = compare(tmp_path, capsys, before, report(second), "--show-cases", "2")
    assert result["examples"][1]["case"][1].endswith("…")
    assert len(result["examples"][1]["case"][1]) == 160
    assert compare(tmp_path, capsys, before, report(second), "--show-cases", "101")[0] == 2


def test_native_pytest_reports_with_equal_totals_can_lose_a_case(tmp_path):
    source = tmp_path / "test_invoice.py"
    for filename, name in (("before", "test_discount"), ("after", "test_renamed")):
        source.write_text(
            f"import pytest\n\ndef {name}():\n    assert 20 - 5 == 15\n\n"
            f"@pytest.mark.skip(reason='{HIDDEN}')\ndef test_external(): pass\n",
            encoding="utf-8",
        )
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-m",
                "pytest",
                "--disable-plugin-autoload",
                "-p",
                "no:cacheprovider",
                "-q",
                f"--junitxml={filename}.xml",
                source.name,
            ],
            cwd=tmp_path,
            capture_output=True,
            check=True,
            timeout=30,
        )
    proc = subprocess.run(
        [sys.executable, "-I", "-B", str(COMPARATOR), "before.xml", "after.xml"],
        cwd=tmp_path,
        capture_output=True,
        check=False,
        timeout=15,
    )
    assert proc.returncode == 1 and not proc.stderr
    result = json.loads(proc.stdout)
    assert result["before"] == result["after"] == {"reported_pass": 1, "pytest.skip": 1}
    assert result["issues"] == {"missing": 1} and result["added"] == 1
    assert HIDDEN.encode() not in proc.stdout


@pytest.mark.parametrize(
    ("baseline", "exit_code"),
    [
        (report(CASE), "0"),
        (report(CASE.replace("/>", "><error/></testcase>"), errors=1), "1"),
        (report(CASE.replace("/>", '><skipped type="pytest.xfail"/></testcase>'), skipped=1), "0"),
        (report(CASE.replace("/>", '><skipped type="pytest.skip"/></testcase>'), skipped=1), "0"),
    ],
)
def test_preservation_is_not_a_reproduced_failure(tmp_path, capsys, baseline, exit_code):
    exits = ("--exit-codes", exit_code, "0")
    assert compare(tmp_path, capsys, baseline, report(CASE), *exits)[0] == 0
    status, result = compare(
        tmp_path, capsys, baseline, report(CASE), *exits, "--require-fix", "mod", "test_previously_collected"
    )
    assert status == 1
    assert result["issues"] == {"target_not_failing_before": 1}
    assert result["required_fixes"] == {"requested": 1, "failure_to_pass": 0}


def test_required_fix_needs_a_unique_identity_and_both_exits(tmp_path, capsys):
    target = ("--require-fix", "mod", HIDDEN)
    exits = ("--exit-codes", "1", "0")
    for args in (target, (*exits, *target, *target), (*exits, "--require-fix", "", HIDDEN)):
        status, result = compare(tmp_path, capsys, report(CASE), report(CASE), *args)
        assert status == 2 and result["status"] == "invalid"
        assert HIDDEN not in json.dumps(result)


def test_fix_requires_exact_case_in_both_runs(tmp_path, capsys):
    failure = CASE.replace("/>", "><failure/></testcase>")
    before = report(failure, failures=1)
    target = ("--require-fix", "mod", "test_previously_collected")
    renamed = report(CASE.replace("mod", "elsewhere"))
    status, result = compare(tmp_path, capsys, before, renamed, "--exit-codes", "1", "0", *target)
    assert status == 1
    assert result["issues"] == {"missing": 1, "target_not_passing_after": 1}
    status, result = compare(
        tmp_path, capsys, before, report(CASE), "--exit-codes", "1", "0", "--require-fix", "mod", HIDDEN
    )
    assert status == 1
    assert result["issues"] == {"target_not_failing_before": 1, "target_not_passing_after": 1}
    assert HIDDEN not in json.dumps(result)


def test_native_recovery_must_match_every_selected_parameter(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    monkeypatch.delenv("PYTEST_PLUGINS", raising=False)
    (tmp_path / "test_values.py").write_text(
        "import pytest\nfrom values import adjust\n"
        "@pytest.mark.parametrize('n', [1, 2, 3])\ndef test_amount(n): assert adjust(n) == n + 1\n",
        encoding="utf-8",
    )
    reports = []
    exits = []
    for label, expr in (("initial", "n + (n == 3)"), ("fixed", "n + 1"), ("regressed", "n + (n != 3)")):
        (tmp_path / "values.py").write_text(f"def adjust(n): return {expr}\n", encoding="utf-8")
        xml = tmp_path / f"{label}.xml"
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-m",
                "pytest",
                "--disable-plugin-autoload",
                "-p",
                "no:cacheprovider",
                "-q",
                f"--junitxml={xml}",
                "test_values.py",
            ],
            cwd=tmp_path,
            capture_output=True,
            timeout=30,
            check=False,
        )
        reports.append(xml.read_text(encoding="utf-8"))
        exits.append(str(proc.returncode))
    assert exits == ["1", "0", "1"]

    def check(index, targets):
        args = [arg for n in targets for arg in ("--require-fix", "test_values", f"test_amount[{n}]")]
        return compare(tmp_path, capsys, reports[0], reports[index], "--exit-codes", exits[0], exits[index], *args)

    status, result = check(1, [1, 2])
    assert status == 0 and result["required_fixes"] == {"requested": 2, "failure_to_pass": 2}
    status, result = check(1, [1, 3])
    assert status == 1 and result["issues"] == {"target_not_failing_before": 1}
    assert result["required_fixes"] == {"requested": 2, "failure_to_pass": 1}
    status, result = check(2, [1, 2])
    assert status == 1 and result["issues"] == {"failure": 1, "unsuccessful_after_run": 1}
    assert result["required_fixes"] == {"requested": 2, "failure_to_pass": 2}


def test_repair_can_pass_while_both_runs_omit_a_required_case(tmp_path, capsys):
    failure = report(CASE.replace("/>", "><failure/></testcase>"), failures=1)
    fix = ("--exit-codes", "1", "0", "--require-fix", "mod", "test_previously_collected")
    assert compare(tmp_path, capsys, failure, report(CASE), *fix)[0] == 0
    gate = (*fix, "--require-pass", "mod", HIDDEN)
    status, result = compare(tmp_path, capsys, failure, report(CASE), *gate)
    assert status == 1 and result["issues"] == {"required_case_missing": 1}
    assert result["required_fixes"] == {"requested": 1, "failure_to_pass": 1}
    assert result["required_passes"] == {"requested": 1, "reported_pass": 0}
    assert HIDDEN not in json.dumps(result)

    extra = CASE.replace("test_previously_collected", HIDDEN)
    wrong = report(CASE + extra.replace("mod", "other"), tests=2)
    assert compare(tmp_path, capsys, failure, wrong, *gate)[0] == 1
    status, result = compare(tmp_path, capsys, failure, report(CASE + extra, tests=2), *gate)
    assert status == 0 and result["required_passes"] == {"requested": 1, "reported_pass": 1}
    assert HIDDEN not in json.dumps(result)


@pytest.mark.parametrize("kind", ["pytest.skip", "pytest.xfail"])
def test_persistent_skip_cannot_satisfy_an_independent_case_list(tmp_path, capsys, kind):
    skipped = CASE.replace("test_previously_collected", HIDDEN).replace("/>", f'><skipped type="{kind}"/></testcase>')
    data = report(CASE + skipped, tests=2, skipped=1)
    gate = (
        "--exit-codes",
        "0",
        "0",
        "--require-pass",
        "mod",
        "test_previously_collected",
        "--require-pass",
        "mod",
        HIDDEN,
    )
    assert compare(tmp_path, capsys, data, data)[0] == 0
    status, result = compare(tmp_path, capsys, data, data, *gate)
    assert status == 1 and result["issues"] == {"required_case_not_passing": 1}
    assert result["required_passes"] == {"requested": 2, "reported_pass": 1}
    assert HIDDEN not in json.dumps(result)


def test_required_final_cases_are_unambiguous_and_need_exits(tmp_path, capsys):
    target = ("--require-pass", "mod", HIDDEN)
    exits = ("--exit-codes", "0", "0")
    for args in (
        target,
        (*exits, *target, *target),
        (*exits, *target, "--require-fix", "mod", HIDDEN),
        (*exits, "--require-pass", "   ", HIDDEN),
    ):
        status, result = compare(tmp_path, capsys, report(CASE), report(CASE), *args)
        assert status == 2 and result["status"] == "invalid"
        assert HIDDEN not in json.dumps(result)


def test_strict_unexpected_pass_is_not_a_reproduced_bug(tmp_path, capsys):
    event = CASE.replace("/>", f'><failure message="[XPASS(strict)] {HIDDEN}"/></testcase>')
    strict = report(event, failures=1)
    target = ("--require-fix", "mod", "test_previously_collected")
    status, result = compare(tmp_path, capsys, strict, report(CASE), "--exit-codes", "1", "0", *target)
    assert status == 1 and result["issues"] == {"target_not_failing_before": 1}
    assert result["before"] == {"pytest.strict_xpass": 1}
    assert HIDDEN not in json.dumps(result)
    status, result = compare(tmp_path, capsys, report(CASE), strict, "--exit-codes", "0", "0")
    assert status == 1
    assert result["issues"] == {"pytest.strict_xpass": 1, "after_exit_mismatch": 1, "no_reported_pass": 1}
