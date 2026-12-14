"""Independent log controls for SQLFluff result reconciliation."""

import hashlib
import json

import audit_swt_pytest as swt
import pytest

TASK = "sqlfluff__sqlfluff-17"
BASE = "a" * 40
PATH = "test/query_test.py"
NODE = PATH + "::test_query"
PATCH = f"diff --git a/{PATH} b/{PATH}\n"
FIX = "diff --git a/query.py b/query.py\n"
COMMAND = "python3 -m pytest -rA " + PATH


def groups():
    return dict(FAIL_TO_PASS=[], PASS_TO_PASS=[], FAIL_TO_FAIL=[], PASS_TO_FAIL=[], UNMATCHED=[])


def summary(rows, counts):
    return [f"collected {len(rows)} items", "==== short test summary info ====", *rows, f"=== {counts} in 0.32s ==="]


def trace(phase):
    commands = ["+ git apply -v -", "Applied patch query.py cleanly."] if phase == "post" else []
    commands += ["+ git apply -v -", f"Applied patch {PATH} cleanly.", "+ " + COMMAND]
    rows = [f"PASSED {NODE}[one two]", f"PASSED {NODE}[one three]"]
    if phase == "pre":
        rows.append(f"FAILED {NODE}[with - spaces] - assert 1 == 2")
        counts = "1 failed, 2 passed, 1 warning"
    else:
        rows.append(f"PASSED {NODE}[with - spaces]")
        counts = "3 passed"
    return "\n".join(
        [*commands, *summary(rows, counts), "+ git checkout " + BASE, "+ git apply /root/pre_state.patch", ""]
    )


@pytest.fixture
def run(tmp_path):
    prediction = tmp_path / "prediction.json"
    payload = [{"instance_id": TASK, "model_name_or_path": "trial", "model_patch": PATCH}]
    prediction.write_bytes(json.dumps(payload).encode())
    base = tmp_path / "study"
    for phase in ("pre", "post"):
        name = f"pred_{phase}__trial"
        folder = base / name / TASK
        folder.mkdir(parents=True)
        spec = dict(
            instance_id=TASK,
            patch_id=name,
            run_id="study",
            repo="sqlfluff/sqlfluff",
            exec_mode="unit_test",
            test_command=COMMAND,
            base_commit=BASE,
            test_directives=[PATH],
            timeout=300,
            patch_list=[PATCH] if phase == "pre" else [FIX, PATCH],
        )
        (folder / "model_patch.diff").write_bytes(PATCH.encode())
        (folder / "exec_spec.json").write_bytes(json.dumps(spec).encode())
        (folder / "test_output.txt").write_bytes(trace(phase).encode())
    done = base / "trial" / TASK
    done.mkdir(parents=True)
    predicted = groups()
    predicted["FAIL_TO_PASS"].append(NODE + "[with")
    predicted["PASS_TO_PASS"].append(NODE + "[one")
    report = dict(
        patch_is_None=False,
        patch_exists=True,
        patch_successfully_applied=True,
        resolved=True,
        added_f2p=1,
        tests_base=groups(),
        tests_pred=predicted,
    )
    (done / "report.json").write_bytes(json.dumps({TASK: report}).encode())
    return [
        "--logs",
        str(tmp_path),
        "--run-id",
        "study",
        "--prediction",
        str(prediction),
        "--prediction-sha256",
        hashlib.sha256(prediction.read_bytes()).hexdigest(),
        "--base-commit",
        BASE,
        "--fix-sha256",
        hashlib.sha256(FIX.encode()).hexdigest(),
    ]


def test_parameter_identities_and_reset_diagnostics(tmp_path, run, capsys):
    path = tmp_path / "study/pred_pre__trial" / TASK / "test_output.txt"
    path.write_bytes(path.read_bytes() + b"error: failed reset\n")
    assert swt.main(run) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["reported_resolved"] and data["execution_qualified"] is False
    assert data["distinct_tests"] == 3 and data["publisher_ids"] == 2
    assert data["transitions"] == {"FAIL_TO_PASS": 1, "PASS_TO_PASS": 2}
    assert data["reset_error_phases"] == ["pre"]
    assert len(data["sha256"]) == 8


def test_new_failure_is_not_an_improvement(tmp_path, run, capsys):
    path = tmp_path / "study/trial" / TASK / "report.json"
    rows = json.loads(path.read_bytes())
    r = rows[TASK]
    r["tests_pred"]["PASS_TO_FAIL"] = r["tests_pred"].pop("PASS_TO_PASS")
    r["tests_pred"]["PASS_TO_PASS"] = []
    r["resolved"] = False
    path.write_bytes(json.dumps(rows).encode())
    log = tmp_path / "study/pred_post__trial" / TASK / "test_output.txt"
    log.write_bytes(
        log.read_bytes()
        .replace(b"PASSED " + NODE.encode() + b"[one", b"FAILED " + NODE.encode() + b"[one")
        .replace(b"3 passed", b"2 failed, 1 passed")
    )
    assert swt.main(run) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["reported_resolved"] is False and data["reported_added_f2p"] == 1


@pytest.mark.parametrize(
    ("name", "old", "new", "message"),
    [
        ("exec_spec.json", b'"timeout": 300', b'"timeout": 100', "settings"),
        ("exec_spec.json", b"pred_post__", b"pred_pre__", "identity"),
        ("exec_spec.json", b"query.py b/query.py", b"query.py b/broken.py", "publisher fix"),
        ("exec_spec.json", b'"study"', b'"other"', "identity"),
        ("exec_spec.json", b"{", b'{"timeout": 300,', "uplicate"),
        ("model_patch.diff", b"diff", b"edit", "test patch"),
        ("test_output.txt", b"PASSED", b"SKIPPED", "summary"),
        ("test_output.txt", b"collected 3", b"collected 4", "Incomplete"),
        ("test_output.txt", b"3 passed", b"4 passed", "totals"),
        ("test_output.txt", b"one three", b"one two", "Duplicate"),
        ("test_output.txt", b"one three", b"one four", "identities"),
        ("test_output.txt", b"cleanly.", b"with errors.", "clean patch"),
        ("test_output.txt", b"+ git checkout", b"# checkout", "native command"),
        ("test_output.txt", b"short test summary info", b"missing", "complete"),
        ("test_output.txt", b"test_query", b"test_other", "identities"),
        ("test_output.txt", b"-m pytest", b"-m unittest", "native command"),
        ("report.json", b'"added_f2p": 1', b'"added_f2p": true', "resolution"),
        ("report.json", b'"resolved": true', b'"resolved": false', "resolution"),
        ("report.json", b'"patch_exists": true', b'"patch_exists": 1', "application"),
        ("report.json", b"test_query", b"test_other", "disagree"),
    ],
)
def test_mixed_or_incomplete_evidence(tmp_path, run, capsys, name, old, new, message):
    part = "trial" if name == "report.json" else "pred_post__trial"
    path = tmp_path / "study" / part / TASK / name
    raw = path.read_bytes()
    assert old in raw
    path.write_bytes(raw.replace(old, new))
    assert swt.main(run) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "unverified" and message in result["error"]


def test_mixed_collisions_cannot_hide_a_regression(tmp_path, run, capsys):
    log = tmp_path / "study/pred_post__trial" / TASK / "test_output.txt"
    log.write_bytes(log.read_bytes().replace(b"PASSED", b"FAILED", 1).replace(b"3 passed", b"1 failed, 2 passed"))
    assert swt.main(run) == 1
    assert "collision" in json.loads(capsys.readouterr().out)["error"]


@pytest.mark.parametrize(
    ("option", "value"),
    [
        ("--run-id", ".."),
        ("--base-commit", "b" * 40),
        ("--prediction-sha256", "1" * 64),
        ("--fix-sha256", "2" * 64),
        ("--run-id", "other"),
    ],
)
def test_reject_foreign_run(run, capsys, option, value):
    run[run.index(option) + 1] = value
    assert swt.main(run) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "unverified"


def test_reject_duplicate_and_unmatched_reported_identities():
    original = groups()
    original["FAIL_TO_PASS"] = ["earlier"]
    predicted = groups()
    predicted["FAIL_TO_PASS"] = ["earlier", NODE]
    report = dict(
        patch_is_None=False,
        patch_exists=True,
        patch_successfully_applied=True,
        resolved=True,
        added_f2p=1,
        tests_base=original,
        tests_pred=predicted,
    )
    transitions = {"earlier": "FAIL_TO_PASS", NODE: "FAIL_TO_PASS"}
    swt._reconcile(report, transitions)
    predicted["UNMATCHED"] = [NODE]
    with pytest.raises(ValueError, match="Duplicate"):
        swt._reconcile(report, transitions)
    predicted["UNMATCHED"] = ["unexpected"]
    with pytest.raises(ValueError, match="disagree"):
        swt._reconcile(report, transitions)


def test_refuse_ambiguous_failure_detail():
    with pytest.raises(ValueError, match="Ambiguous"):
        swt._summary(summary([f"FAILED {NODE}[value] - reason [detail]"], "1 failed"), {PATH})


def test_mixed_early_test_output_is_not_a_valid_report(tmp_path, run, capsys):
    log = tmp_path / "study/pred_pre__trial" / TASK / "test_output.txt"
    log.write_bytes(b"PASSED additional\n" + log.read_bytes())
    assert swt.main(run) == 1
    assert "outside" in json.loads(capsys.readouterr().out)["error"]


def test_reject_reversed_prediction_pair(tmp_path, run, capsys):
    before = tmp_path / "study/pred_pre__trial" / TASK / "test_output.txt"
    after = tmp_path / "study/pred_post__trial" / TASK / "test_output.txt"
    raw = before.read_bytes()
    before.write_bytes(after.read_bytes())
    after.write_bytes(raw)
    assert swt.main(run) == 1
    assert "count or order" in json.loads(capsys.readouterr().out)["error"]


def test_publisher_transition_requires_all_baseline_improvements():
    base = groups()
    base["FAIL_TO_PASS"] = ["earlier"]
    predicted = groups()
    predicted["FAIL_TO_PASS"] = [NODE]
    report = dict(
        patch_is_None=False,
        patch_exists=True,
        patch_successfully_applied=True,
        resolved=False,
        added_f2p=1,
        tests_base=base,
        tests_pred=predicted,
    )
    swt._reconcile(report, {NODE: "FAIL_TO_PASS"})
    report["resolved"] = True
    with pytest.raises(ValueError, match="resolution"):
        swt._reconcile(report, {NODE: "FAIL_TO_PASS"})


def test_summary_preserves_full_names_even_with_shared_prefixes():
    nodes = [f"{NODE}[value {n}]" for n in range(10)]
    rows = [f"PASSED {node}" for node in nodes]
    observed = swt._summary(summary(rows, "10 passed"), {PATH})
    assert list(observed) == nodes
    full, projected = swt._transitions(observed, observed)
    assert len(full) == 10 and projected == {NODE + "[value": "PASS_TO_PASS"}


def test_publisher_count_remains_separate_from_full_transitions():
    names = [f"{NODE}[shared {n}]" for n in range(3)]
    before = dict.fromkeys(names, "FAILED")
    after = dict.fromkeys(names, "PASSED")
    full, projected = swt._transitions(before, after)
    assert list(full.values()) == ["FAIL_TO_PASS"] * 3
    assert projected == {NODE + "[shared": "FAIL_TO_PASS"}


@pytest.mark.parametrize("leading", ["SKIPPED", "ERROR", "PASSED"])
def test_missing_or_unexpected_results_are_not_improvements(leading):
    if leading == "PASSED":
        with pytest.raises(ValueError, match="identities"):
            swt._transitions({}, {NODE: leading})
    else:
        with pytest.raises(ValueError, match="Unsupported"):
            swt._summary(summary([leading + " " + NODE], "1 passed"), {PATH})
