from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from _trial_collection_policy import default_collection_policy
from transfer_benchmark_submission import MAX_MANIFEST_BYTES, plan_handoff, restore, seal
from verify_swe_skills_bench_pytest_result import MAX_REPORT_BYTES, Inventory, main, verify_result
from verify_swe_skills_bench_pytest_result import _console as parse_console
from verify_swe_skills_bench_pytest_result import _junit as parse_junit

FIRST = "../tests/test_example.py::TestExample::test_first"
SECOND = "../tests/test_example.py::TestExample::test_second"
XML_FIRST = "tests.test_example.TestExample::test_first"
XML_SECOND = "tests.test_example.TestExample::test_second"


def _bytes(value: object) -> bytes:
    return json.dumps(value).encode("utf-8")


def _inventory() -> bytes:
    return _bytes(
        {
            "schema_version": 1,
            "pytest_version": "9.0.2",
            "rootdir": "/workspace",
            "min_pass_rate": 1.0,
            "cases": {FIRST: XML_FIRST, SECOND: XML_SECOND},
        }
    )


def _console(*, fail: bool = False) -> bytes:
    status = "FAILED" if fail else "PASSED"
    counts = "1 failed, 1 passed" if fail else "2 passed"
    return (
        "platform linux -- Python 3.12.3, pytest-9.0.2, pluggy-1.6.0\n"
        "rootdir: /workspace\n"
        "collecting ... collected 2 items\n\n"
        f"{FIRST} PASSED [ 50%]\n"
        f"{SECOND} {status} [100%]\n"
        f"================ {counts} in 0.05s ================\n"
    ).encode()


def _junit(*, fail: bool = False) -> bytes:
    failure = "<failure>assertion failed</failure>" if fail else ""
    return (
        f'<testsuites><testsuite tests="2" failures="{int(fail)}" skipped="0" errors="0">'
        '<testcase classname="tests.test_example.TestExample" name="test_first"/>'
        f'<testcase classname="tests.test_example.TestExample" name="test_second">{failure}</testcase>'
        "</testsuite></testsuites>"
    ).encode()


def _publisher(*, fail: bool = False) -> bytes:
    return _bytes(
        {
            "level": "L2",
            "method": "unit_test",
            "status": "failed" if fail else "passed",
            "score": 0.5 if fail else 1.0,
            "details": {
                "passed": 1 if fail else 2,
                "failed": int(fail),
                "total": 2,
                "errors": 0,
                "skipped": 0,
                "min_pass_rate": 1.0,
            },
        }
    )


@pytest.mark.parametrize("fail", [False, True])
def test_admits_reconciled_native_fraction(fail: bool) -> None:
    result = verify_result(
        inventory=_inventory(),
        console=_console(fail=fail),
        junit=_junit(fail=fail),
        publisher=_publisher(fail=fail),
        exit_code=int(fail),
    )
    assert result["score"] == (0.5 if fail else 1.0)
    assert result["case_status"] == {XML_FIRST: "passed", XML_SECOND: "failed" if fail else "passed"}
    assert result["total"] == 2


@pytest.mark.parametrize("exit_code,timed_out", [(2, False), (5, False), (124, True), (0, True)])
def test_nonordinary_exit_never_counts(exit_code: int, timed_out: bool) -> None:
    with pytest.raises(ValueError, match="ordinary test verdict"):
        verify_result(
            inventory=_inventory(),
            console=_console(),
            junit=_junit(),
            publisher=_publisher(),
            exit_code=exit_code,
            timed_out=timed_out,
        )


@pytest.mark.parametrize("timed_out", [0, None])
def test_completed_pytest_requires_an_explicit_timeout_boolean(timed_out):
    with pytest.raises(ValueError, match="ordinary test verdict"):
        verify_result(
            inventory=_inventory(),
            console=_console(),
            junit=_junit(),
            publisher=_publisher(),
            exit_code=0,
            timed_out=timed_out,
        )


@pytest.mark.parametrize(
    "console,match",
    [
        (_console().splitlines(keepends=True)[0] + b"".join(_console().splitlines(keepends=True)[1:5]), "full frozen"),
        (b"".join(_console().splitlines(keepends=True)[:-1]), "terminal pytest summary"),
        (_console().replace(b"2 passed", b"1 passed"), "terminal counts"),
        (_console().replace(b"test_second", b"test_first"), "repeated case"),
        (_console().replace(b"pytest-9.0.2", b"pytest-9.0.3"), "runtime profile"),
        (_console().replace(b"rootdir:", b"=== 1 failed in 0.01s ===\nrootdir:"), "terminal pytest summary"),
        (_console().replace(b"100%", b" 75%"), "progress differs"),
        (_console().replace(b" 50%", b"100%"), "progress differs"),
        (_console().replace(b"rootdir:", b"extra.py::test_error ERROR [ 10%]\nrootdir:"), "unexpected progress"),
        (_console().replace(b"PASSED", b"XPASS"), "unexpected progress"),
        (_console().replace(b"rootdir:", b"collecting ... collected 3 items / 1 deselected\nrootdir:"), "collection"),
        (_console().replace(b"rootdir:", b"extra.py::test_error FAILED [???]\nrootdir:"), "malformed progress"),
    ],
)
def test_console_must_prove_completeness(console: bytes, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        verify_result(inventory=_inventory(), console=console, junit=_junit(), publisher=_publisher(), exit_code=0)


@pytest.mark.parametrize(
    "junit,match",
    [
        (_junit().replace(b"test_second", b"test_other"), "individual outcomes"),
        (_junit().replace(b"test_second", b"test_first"), "duplicate testcase"),
        (_junit().replace(b"</testcase>", b"<skipped/></testcase>"), "native pytest reason"),
        (_junit().replace(b'failures="0"', b'failures="1"'), "suite counts"),
        (_junit().replace(b"</testcase>", b"<system-out><failure/></system-out></testcase>"), "ordinary pass"),
        (_junit().replace(b"</testcase>", b"<system-err/><system-err/></testcase>"), "ordinary pass"),
        (b"<!DOCTYPE testsuites [<!ENTITY unexpected 'x'>]>" + _junit(), "unexpected XML"),
    ],
)
def test_junit_must_confirm_actual_cases(junit: bytes, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        verify_result(inventory=_inventory(), console=_console(), junit=junit, publisher=_publisher(), exit_code=0)


def test_case_outcomes_must_match_even_with_same_totals() -> None:
    swapped = _junit(fail=True).replace(b"test_first", b"temp").replace(b"test_second", b"test_first")
    swapped = swapped.replace(b"temp", b"test_second")
    with pytest.raises(ValueError, match="individual outcomes"):
        verify_result(
            inventory=_inventory(),
            console=_console(fail=True),
            junit=swapped,
            publisher=_publisher(fail=True),
            exit_code=1,
        )


def test_completed_failure_must_match_process_exit() -> None:
    with pytest.raises(ValueError, match="exit code disagrees"):
        verify_result(
            inventory=_inventory(),
            console=_console(fail=True),
            junit=_junit(fail=True),
            publisher=_publisher(fail=True),
            exit_code=0,
        )


@pytest.mark.parametrize(
    "publisher,match",
    [
        (_publisher().replace(b'"score": 1.0', b'"score": 0.5'), "verdict differs"),
        (_publisher().replace(b'"status": "passed"', b'"status": "skipped"'), "verdict differs"),
        (_publisher().replace(b'"total": 2', b'"total": 1'), "counts or threshold"),
        (_publisher().replace(b'"min_pass_rate": 1.0', b'"min_pass_rate": 0.5'), "counts or threshold"),
    ],
)
def test_publisher_fraction_and_counts_must_match(publisher: bytes, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        verify_result(inventory=_inventory(), console=_console(), junit=_junit(), publisher=publisher, exit_code=0)


@pytest.mark.parametrize("rate", [0.0, True, None, "1.0"])
def test_publisher_display_rate_must_be_consistent(rate: object) -> None:
    publisher = json.loads(_publisher())
    publisher["details"]["actual_pass_rate"] = rate
    with pytest.raises(ValueError, match="display rate"):
        verify_result(
            inventory=_inventory(), console=_console(), junit=_junit(), publisher=_bytes(publisher), exit_code=0
        )


def test_rounded_display_rate_does_not_change_exact_score() -> None:
    inventory = json.loads(_inventory())
    inventory["cases"]["third.py::test_third"] = "third::test_third"
    console = (
        _console(fail=True)
        .replace(b"2 items", b"3 items")
        .replace(b" 50%", b" 33%")
        .replace(b"[100%]", b"[ 66%]\nthird.py::test_third PASSED [100%]")
        .replace(b"1 passed", b"2 passed")
    )
    junit = (
        _junit(fail=True)
        .replace(b'tests="2"', b'tests="3"')
        .replace(b"</testsuite>", b'<testcase classname="third" name="test_third"/></testsuite>')
    )
    publisher = json.loads(_publisher(fail=True))
    publisher["score"] = 2 / 3
    publisher["details"].update(total=3, passed=2, actual_pass_rate=0.667)
    result = verify_result(
        inventory=_bytes(inventory), console=console, junit=junit, publisher=_bytes(publisher), exit_code=1
    )
    assert result["score"] == 2 / 3


def test_cli_refuses_truncated_console_with_native_perfect_score(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    evidence = {
        "--inventory": _inventory(),
        "--console": b"".join(_console().splitlines(keepends=True)[:5]),
        "--junit": _junit(),
        "--publisher-result": _publisher(),
    }
    argv = ["--exit-code", "0"]
    for flag, data in evidence.items():
        path = tmp_path / flag.removeprefix("--")
        path.write_bytes(data)
        argv.extend((flag, str(path)))
    assert main(argv) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "native_pytest_result_unverified"
    assert result["score"] is None


MISSING_DEMO = "Demo file absent"


def _candidate_capture(*, has_demo: bool = False) -> tuple[bytes, bytes]:
    files = {"scripts/demo.py": {"sha256": hashlib.sha256(b"x").hexdigest(), "bytes": 1}} if has_demo else {}
    record = {
        "collection_version": 1,
        "status": "collected",
        "policy": default_collection_policy(),
        "files": files,
        "directories": ["scripts"] if has_demo else [],
        "directory_count": int(has_demo),
        "excluded": [],
        "file_count": int(has_demo),
        "total_bytes": int(has_demo),
        "post_inventory_matches": True,
        "atomic_snapshot": False,
        "precondition": "All subject execution must be stopped before capture.",
    }
    raw = _bytes(record)
    receipt = _bytes(
        {
            "status": "grader_tree_rebuilt",
            "submission_manifest_sha256": hashlib.sha256(raw).hexdigest(),
            **{key: record[key] for key in ("file_count", "directory_count", "total_bytes")},
        }
    )
    return raw, receipt


def _skip_arguments(*, has_demo: bool = False) -> dict:
    profile = json.loads(_inventory())
    profile.update(
        {
            "schema_version": 2,
            "collection_policy": default_collection_policy(),
            "candidate_skips": {XML_SECOND: {"missing_file": "scripts/demo.py", "message": MISSING_DEMO}},
        }
    )
    console = (
        _console()
        .replace(f"{SECOND} PASSED".encode(), f"{SECOND} SKIPPED".encode())
        .replace(b"2 passed", b"1 passed, 1 skipped")
    )
    junit = _junit().replace(b'skipped="0"', b'skipped="1"')
    junit = junit.replace(b"</testcase>", f'<skipped type="pytest.skip" message="{MISSING_DEMO}"/></testcase>'.encode())
    publisher = json.loads(_publisher())
    publisher.update(score=0.5, status="failed")
    publisher["details"].update(passed=1, skipped=1)
    manifest, handoff = _candidate_capture(has_demo=has_demo)
    return {
        "inventory": _bytes(profile),
        "console": console,
        "junit": junit,
        "publisher": _bytes(publisher),
        "exit_code": 0,
        "submission_manifest": manifest,
        "handoff_result": handoff,
    }


@pytest.mark.parametrize("show_reason", [True, False])
def test_declared_candidate_skip_stays_in_native_denominator(show_reason: bool) -> None:
    arguments = _skip_arguments()
    if show_reason:
        arguments["console"] = arguments["console"].replace(b"SKIPPED", f"SKIPPED ({MISSING_DEMO})".encode())
    result = verify_result(**arguments)
    assert result["score"] == 0.5
    assert result["passed"] == 1 and result["skipped"] == 1 and result["total"] == 2
    assert result["case_status"][XML_SECOND] == "skipped"
    assert result["candidate_skip_evidence"] == {
        XML_SECOND: {"missing_file": "scripts/demo.py", "message": MISSING_DEMO}
    }
    assert {"submission_manifest", "handoff_result"} <= result["sha256"].keys()


def test_console_skip_reason_must_match_the_frozen_rule() -> None:
    arguments = _skip_arguments()
    arguments["console"] = arguments["console"].replace(b"SKIPPED", b"SKIPPED (different reason)")
    with pytest.raises(ValueError, match="Console reason"):
        verify_result(**arguments)


def test_native_verbose_progress_and_skip_reason(tmp_path: Path) -> None:
    """Compare real terminal progress and JUnit with a predeclared mixed run."""
    root = tmp_path.resolve()
    (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (root / "test_items.py").write_text(
        'import pytest\n@pytest.mark.parametrize("i", range(23))\n'
        'def test_item(i):\n    if i == 2:\n        pytest.skip("missing input")\n    assert i != 3\n',
        encoding="utf-8",
    )
    cases = {f"test_items.py::test_item[{i}]": f"test_items::test_item[{i}]" for i in range(23)}
    expected = {name: {2: "skipped", 3: "failed"}.get(i, "passed") for i, name in enumerate(cases.values())}
    rule = {"message": "missing input", "missing_file": "optional.txt"}
    profile = Inventory(pytest.__version__, str(root), 1.0, cases, {"test_items::test_item[2]": rule}, None)
    run = subprocess.run(
        [sys.executable, "-I", "-B", "-m", "pytest", "-v", "--color=no", "-rs", "--junitxml=run.xml", "test_items.py"],
        cwd=root,
        env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": "", "COLUMNS": "100"},
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert run.returncode == 1, run.stderr
    assert parse_console(run.stdout, profile) == expected
    assert parse_junit((root / "run.xml").read_bytes()) == (expected, {"test_items::test_item[2]": "missing input"})


@pytest.mark.parametrize("change", ["source_present", "wrong_reason", "unknown_case"])
def test_skip_requires_exact_rule_and_absent_candidate_file(change: str) -> None:
    arguments = _skip_arguments(has_demo=change == "source_present")
    if change == "wrong_reason":
        arguments["junit"] = arguments["junit"].replace(MISSING_DEMO.encode(), b"Missing pytest toolchain")
    if change == "unknown_case":
        profile = json.loads(arguments["inventory"])
        profile["candidate_skips"] = {}
        arguments["inventory"] = _bytes(profile)
    with pytest.raises(ValueError, match="declared candidate evidence"):
        verify_result(**arguments)


@pytest.mark.parametrize("captured_path", ["SCRIPTS/demo.py", "SCRIPTS"])
def test_skip_rejects_a_case_equivalent_captured_path(captured_path: str) -> None:
    arguments = _skip_arguments(has_demo=True)
    profile = json.loads(arguments["inventory"])
    profile["candidate_skips"][XML_SECOND]["missing_file"] = captured_path
    arguments["inventory"] = _bytes(profile)
    with pytest.raises(ValueError, match="declared candidate evidence"):
        verify_result(**arguments)


@pytest.mark.parametrize("change", ["missing_manifest", "missing_handoff", "wrong_hash", "incomplete_capture"])
def test_skip_evidence_requires_the_reconstructed_complete_capture(change: str) -> None:
    arguments = _skip_arguments()
    if change == "missing_manifest":
        arguments["submission_manifest"] = None
    elif change == "missing_handoff":
        arguments["handoff_result"] = None
    elif change == "wrong_hash":
        handoff = json.loads(arguments["handoff_result"])
        handoff["submission_manifest_sha256"] = "0" * 64
        arguments["handoff_result"] = _bytes(handoff)
    else:
        arguments["submission_manifest"] = _bytes({"status": "collection_error"})
    with pytest.raises(ValueError):
        verify_result(**arguments)


def test_schema_one_still_rejects_a_fully_reported_skip() -> None:
    arguments = _skip_arguments()
    arguments.update(inventory=_inventory(), submission_manifest=None, handoff_result=None)
    with pytest.raises(ValueError, match="declared candidate evidence"):
        verify_result(**arguments)


def test_complete_pass_also_binds_reconstruction_under_schema_two() -> None:
    arguments = _skip_arguments()
    arguments.update(console=_console(), junit=_junit(), publisher=_publisher())
    result = verify_result(**arguments)
    assert result["score"] == 1.0
    assert result["candidate_skip_evidence"] == {}


def test_large_submission_and_delta_replay_through_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    profile = json.loads(_inventory())
    policy = {**default_collection_policy(), "max_files": 5000}
    profile.update(schema_version=2, candidate_skips={}, collection_policy=policy)
    record = json.loads(_candidate_capture()[0])
    record["policy"] = policy
    before = _bytes(record)
    identity = {"sha256": hashlib.sha256(b"x").hexdigest(), "bytes": 1}
    files = {f"module_{n:04}.py": identity for n in range(5000)}
    record.update(files=files, file_count=len(files), total_bytes=len(files))
    after = _bytes(record)
    delta = plan_handoff(before, after).delta
    receipt = _bytes(
        dict(
            delta,
            status="grader_tree_rebuilt",
            archive_sha256="b" * 64,
            file_count=len(files),
            directory_count=0,
            total_bytes=len(files),
        )
    )
    assert MAX_REPORT_BYTES < min(len(after), len(receipt)) < MAX_MANIFEST_BYTES
    argv = ["--exit-code", "0"]
    for name, data in {
        "inventory": _bytes(profile),
        "console": _console(),
        "junit": _junit(),
        "publisher-result": _publisher(),
        "submission-manifest": after,
        "handoff-result": receipt,
    }.items():
        path = tmp_path / name
        path.write_bytes(data)
        argv.extend(("--" + name, str(path)))
    assert main(argv) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["sha256"]["submission_manifest"] == hashlib.sha256(after).hexdigest()
    assert result["sha256"]["handoff_result"] == hashlib.sha256(receipt).hexdigest()
    retained = tmp_path / "expected.json"
    retained.write_bytes(_bytes(result["sha256"]))
    argv.extend(("--expected-evidence", str(retained)))
    assert main(argv) == 0
    assert json.loads(capsys.readouterr().out) == result
    baseline = tmp_path / "before.json"
    baseline.write_bytes(before)
    argv.extend(("--baseline-manifest", str(baseline), "--archive-sha256", "b" * 64))
    assert main(argv) == 0
    full = json.loads(capsys.readouterr().out)
    assert full.pop("reconstruction_receipt_verified") is True
    assert full == result
    baseline.write_bytes(before + b"\n")
    assert main(argv) == 2
    assert json.loads(capsys.readouterr().out)["score"] is None
    baseline.write_bytes(before)
    (tmp_path / "publisher-result").write_bytes(_publisher() + b"\n")
    assert main(argv) == 2
    rejected = json.loads(capsys.readouterr().out)
    assert rejected["score"] is None and "retained admission" in rejected["error"]


@pytest.mark.parametrize(
    "field", ["submission_manifest", "handoff_result", "publisher", "inventory", "console", "junit"]
)
def test_size_limit_depends_on_evidence_kind(field: str) -> None:
    arguments = _skip_arguments()
    limit = MAX_MANIFEST_BYTES if field in {"submission_manifest", "handoff_result"} else MAX_REPORT_BYTES
    arguments[field] = arguments[field].ljust(limit + 1)
    with pytest.raises(ValueError, match="size bound"):
        verify_result(**arguments)


def test_replay_rejects_another_complete_submission_even_when_all_tests_pass() -> None:
    original = _skip_arguments()
    original.update(console=_console(), junit=_junit(), publisher=_publisher())
    admitted = verify_result(**original)
    retained = _bytes(admitted["sha256"])
    assert verify_result(**original, expected_evidence=retained) == admitted
    manifest, receipt = _candidate_capture(has_demo=True)
    other = dict(original, submission_manifest=manifest, handoff_result=receipt)
    assert verify_result(**other)["score"] == admitted["score"]
    with pytest.raises(ValueError, match="retained admission"):
        verify_result(**other, expected_evidence=retained)


@pytest.mark.parametrize("change", ["missing", "extra", "null", "console", "receipt", "duplicate"])
def test_replay_requires_the_entire_original_digest_map(change: str) -> None:
    args = _skip_arguments()
    hashes = verify_result(**args)["sha256"]
    if change == "missing":
        del hashes["handoff_result"]
    elif change == "extra":
        hashes["other"] = "0" * 64
    elif change == "console":
        args["console"] += b"\n"
    elif change == "receipt":
        args["handoff_result"] += b"\n"
    retained = _bytes(hashes)
    if change == "null":
        retained = b"null"
    elif change == "duplicate":
        retained = retained[:-1] + b', "console": ' + _bytes(hashes["console"]) + b"}"
    with pytest.raises(ValueError):
        verify_result(**args, expected_evidence=retained)


def test_skipped_count_must_match_publisher_result() -> None:
    arguments = _skip_arguments()
    publisher = json.loads(arguments["publisher"])
    publisher["details"]["skipped"] = 0
    arguments["publisher"] = _bytes(publisher)
    with pytest.raises(ValueError, match="counts or threshold"):
        verify_result(**arguments)


def test_skip_rule_cannot_use_a_file_excluded_from_capture() -> None:
    arguments = _skip_arguments()
    profile = json.loads(arguments["inventory"])
    profile["candidate_skips"][XML_SECOND]["missing_file"] = "cache/__pycache__/demo.py"
    arguments["inventory"] = _bytes(profile)
    with pytest.raises(ValueError, match="outside the capture scope"):
        verify_result(**arguments)


@pytest.mark.parametrize(
    "change",
    [
        "none",
        "baseline-only",
        "digest-only",
        "digest",
        "manifest",
        "delete",
        "version",
        "policy",
        "schema-one",
        "oversize",
    ],
)
def test_complete_replay_requires_consistent_capture_pair_and_archive(change):
    args = _skip_arguments()
    before = _candidate_capture(has_demo=True)[0]
    after = args["submission_manifest"]
    receipt = json.loads(args["handoff_result"])
    receipt.update(plan_handoff(before, after).delta, archive_sha256="a" * 64)
    args.update(baseline_manifest=before, archive_sha256="a" * 64, handoff_result=_bytes(receipt))
    if change == "none":
        result = verify_result(**args)
        assert result["reconstruction_receipt_verified"] is True
        assert result["skipped"] == 1
        return
    if change == "baseline-only":
        del args["archive_sha256"]
    elif change == "digest-only":
        del args["baseline_manifest"]
    elif change == "digest":
        args["archive_sha256"] = "b" * 64
    elif change == "manifest":
        args["baseline_manifest"] = after
    elif change == "delete":
        args["handoff_result"] = _bytes(dict(receipt, deletes=[]))
    elif change == "version":
        args["handoff_result"] = _bytes(dict(receipt, handoff_version=True))
    elif change == "policy":
        profile = json.loads(args["inventory"])
        profile["collection_policy"]["max_files"] -= 1
        args["inventory"] = _bytes(profile)
    elif change == "schema-one":
        args.update(inventory=_inventory(), submission_manifest=None, handoff_result=None)
    else:
        args["baseline_manifest"] = before.ljust(MAX_MANIFEST_BYTES + 1)
    with pytest.raises(ValueError):
        verify_result(**args)


def test_replay_of_real_archive_keeps_deleted_candidate_case_in_denominator(tmp_path: Path) -> None:
    arguments = _skip_arguments()
    before = _candidate_capture(has_demo=True)[0]
    plan = plan_handoff(before, arguments["submission_manifest"])
    base = tmp_path / "base"
    (base / "scripts").mkdir(parents=True)
    (base / "scripts/demo.py").write_bytes(b"x")
    candidate = tmp_path / "empty"
    candidate.mkdir()
    bundle = tmp_path / "changes.tar"
    digest = seal(plan, candidate, bundle)["archive_sha256"]
    receipt = restore(plan, base, bundle, digest, tmp_path / "rebuilt")
    assert receipt["deletes"] == ["scripts/demo.py"]
    arguments["handoff_result"] = _bytes(receipt)
    original = verify_result(**arguments)
    assert "reconstruction_receipt_verified" not in original
    result = verify_result(
        **arguments,
        baseline_manifest=before,
        archive_sha256=digest,
        expected_evidence=_bytes(original["sha256"]),
    )
    assert result.pop("reconstruction_receipt_verified") is True
    assert result == original
    assert result["total"] == 2 and result["skipped"] == 1 and result["score"] == 0.5
