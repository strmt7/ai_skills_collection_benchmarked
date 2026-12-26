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
