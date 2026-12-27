"""Independent negative controls for the SWE-bench PHP publisher rehearsal."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _swebench_controls as native
import pytest
import qualify_swebench_multilingual as control

LOG = """Applied patch tests/example.php cleanly.
+ : '>>>>> Start Test Output'
OK (2 tests, 5 assertions)
+ : '>>>>> End Test Output'
>>>>> Test Exit Code: 0
"""


def test_held_cases_remain_visible() -> None:
    report = json.loads(control.REPORT.read_bytes())
    assert report["model_invocations"] == 0
    assert tuple(report["cases"]) == control.CASES
    images = (control.SUITE / "linux-amd64.txt").read_text(encoding="ascii").splitlines()
    for case in report["cases"].values():
        inputs, observed = case["inputs"], case["observed"]
        assert inputs["image"] in images and inputs["multiple_file_headers"] > 1
        assert inputs["fail_to_pass"] == 1 and inputs["pass_to_pass"] > 0
        for arm in ("unchanged", "reference"):
            item = observed[arm]
            assert item["executed"] == sum(item["statuses"].values())
            assert item["executed"] == 1 + inputs["pass_to_pass"] + item["extra_cases"]
    first, second, third = [case["observed"] for case in report["cases"].values()]
    assert not first["holds"] and first["reference"]["resolved"]
    assert second["reference"]["resolved"] and second["reference"]["test_exit"] == 1
    assert second["reference"]["extra_nonpasses"] == 1 and second["holds"]
    assert not third["reference"]["resolved"] and "dependency_setup_requires_verification" in third["holds"]


@pytest.mark.parametrize(
    "invalid",
    [
        LOG + LOG,
        LOG.replace("cleanly.", "failed."),
        LOG.replace(">>>>> Start Test Output", ""),
        LOG.replace(">>>>> End Test Output", ""),
        LOG.replace("Test Exit Code: 0", "Test Exit Code:"),
        LOG + ">>>>> Test Exit Code: 0\n",
        LOG.replace("OK (2 tests, 5 assertions)", ""),
    ],
)
def test_incomplete_or_ambiguous_test_log(invalid: str) -> None:
    assert control.test_summary(LOG, 1) == (0, 2)
    with pytest.raises(ValueError):
        control.test_summary(invalid, 1)


def grade(tmp_path: Path, statuses: dict[str, str], *, exit_code: int = 0) -> dict[str, Any]:
    fake = SimpleNamespace(
        get_logs_eval=lambda *_: (statuses, True),
        get_eval_report=lambda *_: {"id": {"resolved": True, "patch_successfully_applied": True}},
        parse_test_exit_code=lambda _: exit_code,
    )
    spec = SimpleNamespace(instance_id="id", FAIL_TO_PASS=["repair"], PASS_TO_PASS=["retained"])
    path = tmp_path / "log"
    path.write_text(LOG, encoding="utf-8")
    return control.summarize_log(spec, path, "", {"test_files": 1}, fake)[0]


def test_test_command_and_case_identities_must_match(tmp_path: Path) -> None:
    passed = {"repair": "PASSED", "retained": "PASSED"}
    assert grade(tmp_path, passed)["resolved"]
    with pytest.raises(ValueError, match="named cases"):
        grade(tmp_path, {"repair": "PASSED", "new": "PASSED"})
    with pytest.raises(ValueError, match="Inconsistent"):
        grade(tmp_path, {"repair": "PASSED"})
    with pytest.raises(ValueError, match="Inconsistent"):
        grade(tmp_path, passed, exit_code=1)


def test_treat_skipped_regression_as_unqualified_even_if_publisher_counts_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = SimpleNamespace(FAIL_TO_PASS=["repair"], PASS_TO_PASS=["stable"], eval_script_list=[])
    records = [
        ({"resolved": False, "test_exit": 1, "extra_nonpasses": 0}, {"repair": "FAILED", "stable": "PASSED"}),
        ({"resolved": True, "test_exit": 0}, {"repair": "PASSED", "stable": "SKIPPED"}),
    ]
    monkeypatch.setattr(control, "import_module", lambda _: None)
    monkeypatch.setattr(control, "summarize_log", lambda *_: records.pop(0))
    observed = control.compare_controls(spec, {"unchanged": Path("a"), "reference": Path("b")}, "ref", {})
    assert observed["reference"]["resolved"] is True
    assert observed["holds"] == ["reference_not_clean"]


def test_reject_wrong_dataset_before_using_runtime(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    private = tmp_path / "private-input.parquet"
    private.write_bytes(b"private-input")
    args = [
        "--parquet",
        str(private),
        "--task",
        control.CASES[0],
        "--output",
        str(control.ROOT / ".venv/control-wrong-source"),
        "--runtime",
        str(tmp_path / "unused.json"),
        "--check",
        "--json",
    ]
    assert control.main(args) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}


def test_cleanup_targets_only_owned_image() -> None:
    removed: list[list[str]] = []
    info = {"Image": "other", "Config": {"Labels": {"owner": "trial", "source": "root"}}}
    client: Any = SimpleNamespace(
        ids=lambda _: [] if removed else ["id"],
        inspect=lambda _: info,
        run=lambda label, argv, **_: removed.append(argv),
        owner_label="owner",
        root_label="source",
        root_id="root",
        image_id="expected",
    )
    with pytest.raises(RuntimeError, match="ownership"):
        native._remove_owned(client, "trial")
    assert not removed
    info["Image"] = "expected"
    native._remove_owned(client, "trial")
    assert removed == [["container", "rm", "--force", "id"]]
