from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from pathlib import Path
from typing import Any

import _confirmation as confirmation
import pytest
from report_development_plan import PLAN, main, summarize


@pytest.fixture
def plan() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "objective_status": "active_and_incomplete",
        "release_hold": True,
        "requirements": {"R1": "Keep the original", "R2": "Verify maintained output"},
        "tasks": [
            {"id": "P0", "title": "Read inputs", "status": "complete", "depends_on": [], "requirements": ["R1"]},
            {
                "id": "P1",
                "title": "Verify output",
                "status": "held",
                "depends_on": ["P0"],
                "requirements": ["R2"],
                "next_action": "Complete the scoped output check.",
            },
            {"id": "P2", "title": "Audit", "status": "pending", "depends_on": ["P1"], "requirements": ["R1", "R2"]},
        ],
    }


def test_selects_one_task_with_current_prerequisite_state(plan: dict[str, Any]) -> None:
    report = summarize(plan, "P2")
    assert report["objective_status"] == "active_and_incomplete"
    assert report["release_hold"] is True
    assert report["tasks"] == [
        {
            "id": "P2",
            "title": "Audit",
            "status": "pending",
            "depends_on": [{"id": "P1", "status": "held"}],
            "requirements": ["R1", "R2"],
            "next_action": "",
        }
    ]
    assert [task["id"] for task in summarize(plan)["tasks"]] == ["P0", "P1", "P2"]


@pytest.mark.parametrize(
    ("row", "field", "replacement", "message"),
    [
        (2, "id", "P1", "duplicate task identifier"),
        (2, "depends_on", ["P9"], "Unknown prerequisites"),
        (1, "depends_on", ["P2"], "prerequisites contain a cycle"),
        (2, "depends_on", ["P1", "P1"], "Duplicate identifiers"),
        (1, "requirements", ["R9"], "Unknown requirements"),
        (2, "status", "complete", "still has open prerequisites"),
    ],
)
def test_rejects_inconsistent_development_graph(
    plan: dict[str, Any], row: int, field: str, replacement: str | list[str], message: str
) -> None:
    plan["tasks"][row][field] = replacement
    with pytest.raises(ValueError, match=message):
        summarize(plan)


def test_rejects_requirement_without_work_package(plan: dict[str, Any]) -> None:
    plan["requirements"]["R3"] = "Add an uncovered requirement"
    with pytest.raises(ValueError, match="Unassigned requirements"):
        summarize(plan)


def test_current_work_order_reconciles_every_requirement() -> None:
    order = json.loads(PLAN.read_bytes())
    report = summarize(order)
    assert set(order["requirements"]) == {item for task in report["tasks"] for item in task["requirements"]}
    audit = summarize(order, "P11")["tasks"][0]
    actual = {task["id"]: task["status"] for task in order["tasks"]}
    assert all(actual[item["id"]] == item["status"] for item in audit["depends_on"])


def test_current_pilots_never_count_toward_final_breadth(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--task", "P6", "--json"]) == 0
    expected = json.loads(capsys.readouterr().out)["confirmation"]
    assert expected == dict(
        distinct_tasks=0,
        distinct_profiles=0,
        minimum_tasks=2000,
        benchmarks=[],
        minimum_benchmarks=4,
        pending_studies=0,
        breadth_met=False,
        results=[],
    )
    assert main(["--task", "P11"]) == 0
    assert "Final paired tasks 0/2,000" in capsys.readouterr().out
    order = json.loads(PLAN.read_bytes())
    for task in order["tasks"]:
        task["status"] = "complete"
    order["confirmation"] = {"distinct_tasks": 50000, "breadth_met": True}
    with pytest.raises(ValueError, match="coverage is insufficient"):
        summarize(order)


def _register(tmp_path: Path, suite: str, offset: int, n: int, **overrides: Any) -> None:
    def digest(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()

    windows = [digest(f"window-{suite}-{offset}-{i}") for i in range(0, n, 4)]
    identities = [
        [
            digest(f"run-{suite}-{offset}-{i}"),
            *(digest(f"reply-{suite}-{offset}-{i}-{j}") for j in range(1 + 2 * min(4, n - i))),
        ]
        for i in range(0, n, 4)
    ]
    record: dict[str, Any] = {
        "scope": "muse_publisher_confirmation",
        "benchmark": suite,
        "conditions": ["default", "collection"],
        "plan_sha256": digest(f"plan-{suite}-{offset}-{n}"),
        "source_sha256": digest("source"),
        "grader_sha256": digest("grader"),
        "subject_sha256": digest("subject"),
        "settings_sha256": digest("settings"),
        "guidance_sha256": digest("guidance"),
        "exposure_review_sha256": digest("exposure"),
        "study_sha256": digest(f"study-{suite}-{offset}"),
        "batch_records_sha256": digest(f"batch-{suite}-{offset}"),
        "window_records_sha256": windows,
        "window_ids_sha256": identities,
        "records_sha256": digest(json.dumps([windows, identities], separators=(",", ":"))),
        "pairs": [
            {
                "publisher_id_sha256": digest(f"id-{i}"),
                "task_sha256": digest(f"content-{i}"),
                "default": True,
                "collection": False,
                **overrides,
            }
            for i in range(offset, offset + n)
        ],
    }
    path = f"{suite}-{offset}.json"
    confirmation.ENROLLMENTS[record["plan_sha256"]] = confirmation.enrollment_digest(record)
    body = json.dumps(record)
    (tmp_path / path).write_bytes(body.encode())
    confirmation.REVIEWS[path] = (suite, digest(body))


@pytest.fixture
def receipts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(confirmation, "REVIEWS", {})
    monkeypatch.setattr(confirmation, "ENROLLMENTS", {})
    monkeypatch.setattr(confirmation, "ROOT", tmp_path)
    return tmp_path


@pytest.mark.parametrize(
    ("origin", "identifier"),
    [
        ("humaneval", "HumanEval/29"),
        ("mbpp", "Mbpp/270"),
        ("testeval", "4"),
        ("testeval", "685"),
        ("testeval", "1582"),
        ("skillsbench", "dialogue-parser"),
        ("skillsbench", "python-scala-translation"),
        ("swe-skills-bench", "swe-skills-bench/batch10/prometheus-configuration"),
        ("github", "pallets/click:issue/3019"),
        ("github", "pytest-dev/pytest:pull/10081"),
        ("swe-bench", "pytest-dev__pytest-10081"),
        ("benchflow-ai/skillsbench", "tasks/simpo-code-reproduction"),
        ("ifeval", "1069"),
        ("ifeval", "1348"),
        ("aime", "2025/0"),
        ("aime", "2026/30"),
        ("gsm8k", "test.jsonl/300"),
        ("bbh", "logical_deduction_seven_objects.json/217"),
        ("swe-bench", "briannesbitt__carbon-3005"),
        ("swe-bench", "php-cs-fixer__php-cs-fixer-7635"),
    ],
)
def test_exposed_tasks_cannot_be_enrolled_under_another_suite(receipts: Path, origin: str, identifier: str) -> None:
    key = confirmation.publisher_digest(origin, identifier)
    with pytest.raises(ValueError, match="Development task"):
        _register(receipts, "independent-variant", 0, 1, publisher_id_sha256=key)
    assert not confirmation.ENROLLMENTS


def test_development_inventory_binds_the_original_split() -> None:
    groups = confirmation.development_tasks()
    assert sum(map(len, groups.values())) == 370
    assert len(groups["bigcodebench"]) == 32
    assert groups["skillsbench"] == ["dialogue-parser"]
    assert len(groups["testeval"]) == 25
    assert len(groups["humaneval"]) == len(groups["mbpp"]) == 36
    result = confirmation.ROOT / "artifacts/external-benchmark-integrations/swe-multilingual-v1/result.json"
    expected = json.loads(result.read_bytes())["groups"]["development"]
    assert len(groups["swe-bench"]) == expected["tasks"] == 124
    payload = json.dumps(groups["swe-bench"], separators=(",", ":")).encode()
    assert hashlib.sha256(payload).hexdigest() == expected["assignments_sha256"]


def test_exposure_check_fails_closed_on_drift(receipts: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    changed = receipts / "changed.json"
    changed.write_bytes(b"{}")
    monkeypatch.setattr(confirmation, "DEVELOPMENT", changed)
    with pytest.raises(ValueError, match="inventory changed"):
        _register(receipts, "other", 0, 1)


@pytest.mark.parametrize(
    ("suite", "count", "enough"), [("suite3", 500, True), ("suite3", 499, False), ("suite2", 500, False)]
)
def test_breadth_requires_tasks_and_separate_benchmarks(receipts: Path, suite: str, count: int, enough: bool) -> None:
    for i in range(3):
        _register(receipts, f"suite{i}", i * 500, 500)
    _register(receipts, suite, 1500, count)
    # All pairs are losses. Counting coverage must never select on outcomes.
    result = confirmation.coverage()
    assert result["breadth_met"] is enough and result["distinct_tasks"] == 1500 + count
    assert result["pending_studies"] == 0
    assert len(result["results"]) == 4
    for study in result["results"]:
        assert study["percent"] == {"default": 100, "collection": 0}
        assert study["delta_pp"] == -100 and study["losses"] == study["measured_pairs"]
        assert study["wins"] == study["ties"] == 0


@pytest.mark.parametrize("field", ["subject_sha256", "settings_sha256"])
def test_distinct_profiles_cannot_combine_to_reach_the_floor(receipts: Path, field: str, capsys) -> None:
    for i in range(4):
        _register(receipts, f"suite{i}", i * 500, 500)
    path = receipts / "suite3-1500.json"
    changed = json.loads(path.read_bytes())
    changed[field] = "d" * 64
    confirmation.ENROLLMENTS[changed["plan_sha256"]] = confirmation.enrollment_digest(changed)
    raw = json.dumps(changed).encode()
    path.write_bytes(raw)
    confirmation.REVIEWS[path.name] = ("suite3", hashlib.sha256(raw).hexdigest())
    result = confirmation.coverage()
    assert result["distinct_tasks"] == 2000 and len(result["benchmarks"]) == 4
    assert result["distinct_profiles"] == 2 and not result["breadth_met"]
    assert len({row["profile_sha256"] for row in result["results"]}) == 2
    assert main(["--task", "P6"]) == 0
    assert "cannot combine" in capsys.readouterr().out
    order = json.loads(PLAN.read_bytes())
    for task in order["tasks"]:
        task["status"] = "complete"
    with pytest.raises(ValueError, match="coverage is insufficient"):
        summarize(order)


def test_omitting_an_entire_study_blocks_completion_above_the_floor(receipts: Path) -> None:
    for i in range(5):
        _register(receipts, f"suite{i}", i * 500, 500)
    del confirmation.REVIEWS["suite4-2000.json"]
    result = confirmation.coverage()
    assert result["distinct_tasks"] == 2000 and len(result["benchmarks"]) == 4
    assert result["pending_studies"] == 1 and not result["breadth_met"]


@pytest.mark.parametrize(
    "change",
    [
        "unregistered",
        "omission",
        "replacement",
        "id_swap",
        "study",
        "source",
        "grader",
        "settings",
        "guidance",
        "subject",
        "exposure_review",
        "plan",
    ],
)
def test_reviewed_results_must_match_prior_enrollment(receipts: Path, change: str) -> None:
    _register(receipts, "suite", 0, 3)
    path = receipts / "suite-0.json"
    record = json.loads(path.read_bytes())
    pairs = record["pairs"]
    if change == "unregistered":
        confirmation.ENROLLMENTS.clear()
    elif change == "omission":
        pairs.pop()
    elif change == "replacement":
        pairs[0]["task_sha256"] = "b" * 64
    elif change == "id_swap":
        a, b = pairs[:2]
        a["task_sha256"], b["task_sha256"] = b["task_sha256"], a["task_sha256"]
    else:
        record[change + "_sha256"] = "c" * 64
    raw = json.dumps(record).encode()
    path.write_bytes(raw)
    confirmation.REVIEWS[path.name] = ("suite", hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError, match="preregistration"):
        confirmation.coverage()


@pytest.mark.parametrize(
    "change", ["absent", "type", "extra", "short", "digest", "reordered", "internal", "shared", "study", "batch"]
)
def test_review_rejects_missing_or_reused_window_evidence(receipts: Path, change: str) -> None:
    _register(receipts, "a", 0, 5)
    _register(receipts, "b", 5, 5)
    first = json.loads((receipts / "a-0.json").read_bytes())
    path = receipts / "b-5.json"
    second = json.loads(path.read_bytes())
    windows = second["window_records_sha256"]
    if change == "absent":
        del second["window_records_sha256"]
    elif change == "type":
        second["window_records_sha256"] = "ab"
    elif change == "extra":
        windows.append("f" * 64)
    elif change == "short":
        windows.pop()
    elif change == "digest":
        windows[0] = "not a digest"
    elif change == "reordered":
        windows.reverse()
    elif change == "internal":
        windows[0] = windows[1]
    elif change == "shared":
        windows[1] = first["window_records_sha256"][0]
    else:
        field = "study_sha256" if change == "study" else "batch_records_sha256"
        second[field] = first[field]
    if change != "reordered":
        evidence = [windows, second["window_ids_sha256"]]
        second["records_sha256"] = hashlib.sha256(json.dumps(evidence, separators=(",", ":")).encode()).hexdigest()
    raw = json.dumps(second).encode()
    path.write_bytes(raw)
    confirmation.REVIEWS[path.name] = ("b", hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError, match="window|fingerprint|batch"):
        confirmation.coverage()


@pytest.mark.parametrize(
    "change", ["run", "control", "answer", "within", "between", "order", "partial", "extra", "type", "raw", "missing"]
)
def test_review_checks_individual_attempts_across_distinct_batches(receipts: Path, change: str) -> None:
    _register(receipts, "a", 0, 5)
    _register(receipts, "b", 5, 5)
    prior = json.loads((receipts / "a-0.json").read_bytes())["window_ids_sha256"]
    path = receipts / "b-5.json"
    receipt = json.loads(path.read_bytes())
    rows = receipt["window_ids_sha256"]
    error = "Reused confirmation run or response ID"
    if change == "run":
        rows[1][0] = prior[0][0]
    elif change == "control":
        rows[1][2] = prior[0][1]
    elif change == "answer":
        rows[0][1] = prior[1][-1]
    elif change == "within":
        rows[0][-1] = rows[0][2]
    elif change == "between":
        rows[1][1] = rows[0][1]
    else:
        error = "window|fingerprint"
        if change == "order":
            rows[0][2:4] = reversed(rows[0][2:4])
        elif change == "partial":
            rows[-1].pop()
        elif change == "extra":
            rows[1].append("c" * 64)
        elif change == "type":
            rows[1] = "abcd"
        elif change == "raw":
            rows[1][0] = "unhashed"
        else:
            rows.pop()
    if change != "order":
        evidence = [receipt["window_records_sha256"], rows]
        receipt["records_sha256"] = hashlib.sha256(json.dumps(evidence, separators=(",", ":")).encode()).hexdigest()
    raw = json.dumps(receipt).encode()
    path.write_bytes(raw)
    confirmation.REVIEWS[path.name] = ("b", hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError, match=error):
        confirmation.coverage()


@pytest.mark.parametrize("conflict", ["subject_sha256", "settings_sha256", "benchmark", "private_input"])
def test_one_batch_has_one_protocol_and_one_study_per_suite(receipts: Path, conflict: str) -> None:
    suite = "a" if conflict == "benchmark" else "b"
    _register(receipts, "a", 0, 4)
    _register(receipts, suite, 4, 4)
    first = json.loads((receipts / "a-0.json").read_bytes())
    path = receipts / f"{suite}-4.json"
    second = json.loads(path.read_bytes())
    for name in ("study_sha256", "batch_records_sha256"):
        second[name] = first[name]
    if conflict != "benchmark":
        second[conflict] = "d" * 64
    confirmation.ENROLLMENTS[second["plan_sha256"]] = confirmation.enrollment_digest(second)
    raw = json.dumps(second).encode()
    path.write_bytes(raw)
    confirmation.REVIEWS[path.name] = (suite, hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError, match="batch|fields"):
        confirmation.coverage()


def test_plan_reports_paired_rates_without_averaging_protocols(receipts: Path, capsys) -> None:
    _register(receipts, "suite", 0, 1)
    _register(receipts, "suite", 1, 3, collection=True, default=False)
    assert main(["--task", "P6"]) == 0
    output = capsys.readouterr().out
    assert "default 100.00% · collection 0.00% · -100.00 pp · wins 0 · losses 1 · ties 0" in output
    assert "default 0.00% · collection 100.00% · +100.00 pp · wins 3 · losses 0 · ties 0" in output
    assert "75.00%" not in output


def test_complete_comparison_reports_all_plans_and_both_types_of_ties(receipts: Path, capsys) -> None:
    _register(receipts, "a", 0, 500, default=False, collection=True)
    _register(receipts, "b", 500, 500)
    _register(receipts, "c", 1000, 500, collection=True)
    _register(receipts, "d", 1500, 500, default=False)
    _register(receipts, "d", 2000, 8)
    assert main(["--task", "P6", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)["confirmation"]
    assert report["breadth_met"] and report["distinct_profiles"] == 1
    family = report["uncertainty"]
    assert family["status"] == "diagnostic_only" and family["comparisons"] == 5
    assert Fraction(**family["family_alpha"]) == Fraction(1, 20)
    a, b, both, neither, short = sorted(report["results"], key=lambda row: (row["benchmark"], -row["measured_pairs"]))
    assert Fraction(**a["exact_p_value"]) == Fraction(1, 2**499)
    assert Fraction(**a["adjusted_p_value"]) == Fraction(5, 2**499)
    assert b["adjusted_p_value"] == a["adjusted_p_value"]
    assert Fraction(**short["adjusted_p_value"]) == Fraction(5, 128)
    low, high = a["simultaneous_interval_pp"]
    assert high == 100 and low > 0 and b["simultaneous_interval_pp"] == [-high, -low]
    assert both["both_passed"] == neither["neither_passed"] == 500
    assert both["neither_passed"] == neither["both_passed"] == 0
    for tied in (both, neither):
        assert Fraction(**tied["adjusted_p_value"]) == Fraction(**tied["exact_p_value"]) == 1
        left, right = tied["simultaneous_interval_pp"]
        assert left < 0 < right
    assert main(["--task", "P11"]) == 0
    text = capsys.readouterr().out
    assert "Diagnostic 95% simultaneous intervals across 5 plans" in text
    assert text.count("Guided minus default interval") == 5

    del confirmation.REVIEWS["d-2000.json"]
    assert main(["--task", "P6", "--json"]) == 0
    pending = json.loads(capsys.readouterr().out)["confirmation"]
    assert pending["pending_studies"] == 1 and "uncertainty" not in pending
    assert all("adjusted_p_value" not in row for row in pending["results"])


def test_large_study_preserves_all_scores_without_partial_intervals(receipts: Path) -> None:
    for i in range(3):
        _register(receipts, f"suite{i}", i, 1)
    _register(receipts, "large", 3, 5001)
    report = summarize(json.loads(PLAN.read_bytes()), "P6")["confirmation"]
    assert report["breadth_met"] and report["distinct_tasks"] == 5004
    assert report["uncertainty"] == {"status": "outside_method_limits"}
    assert all("simultaneous_interval_pp" not in row for row in report["results"])


@pytest.mark.parametrize("value", [None, "", "a" * 63, "Z" * 64, True, 1])
def test_registration_cannot_omit_the_verified_study(receipts: Path, value: object) -> None:
    _register(receipts, "suite", 0, 3)
    record = json.loads((receipts / "suite-0.json").read_bytes())
    if value is None:
        del record["study_sha256"]
    else:
        record["study_sha256"] = value
    with pytest.raises(ValueError, match="fingerprint"):
        confirmation.enrollment_digest(record)


def test_enrollment_precedes_outcomes_and_ignores_reporting_order(receipts: Path) -> None:
    _register(receipts, "suite", 0, 3)
    record = json.loads((receipts / "suite-0.json").read_bytes())
    expected = confirmation.ENROLLMENTS[record["plan_sha256"]]
    del record["records_sha256"]
    for pair in record["pairs"]:
        del pair["default"], pair["collection"]
    record["pairs"].reverse()
    assert confirmation.enrollment_digest(record) == expected
    record["pairs"].append(record["pairs"][0])
    with pytest.raises(ValueError, match="Duplicate publisher ID"):
        confirmation.enrollment_digest(record)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("scope", "public_development"),
        ("benchmark", "unregistered"),
        ("conditions", ["collection", "collection"]),
        ("grader_sha256", None),
        ("pairs", []),
    ],
)
def test_approved_digest_alone_cannot_admit_a_pilot(receipts: Path, field: str, value: object) -> None:
    _register(receipts, "suite", 0, 1)
    path = receipts / "suite-0.json"
    report = json.loads(path.read_bytes())
    report[field] = value
    raw = json.dumps(report).encode()
    path.write_bytes(raw)
    confirmation.REVIEWS[path.name] = ("suite", hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError):
        confirmation.coverage()


@pytest.mark.parametrize("defect", ["content", "id", "missing", "token_count", "changed"])
def test_reject_invalid_confirmation(receipts: Path, defect: str) -> None:
    _register(receipts, "suite", 0, 1)
    if defect == "content":
        _register(receipts, "another", 0, 1, publisher_id_sha256=hashlib.sha256(b"different").hexdigest())
    elif defect == "id":
        _register(receipts, "suite", 1, 1, publisher_id_sha256=hashlib.sha256(b"id-0").hexdigest())
    elif defect == "changed":
        (receipts / "suite-0.json").write_bytes(b"{}")
    else:
        _register(receipts, "suite", 1, 1, collection=None if defect == "missing" else 123)
    with pytest.raises(ValueError):
        confirmation.coverage()


def test_derived_benchmark_cannot_recount_an_issue_with_different_prompt_bytes(receipts: Path) -> None:
    shared = confirmation.publisher_digest("swe-bench", "demo__repo-12")
    _register(receipts, "repair", 0, 1, publisher_id_sha256=shared)
    _register(receipts, "test-generation", 1, 1, publisher_id_sha256=shared)
    with pytest.raises(ValueError, match="Repeated publisher task"):
        confirmation.coverage()


def test_different_issues_cannot_claim_the_same_transcripts(receipts: Path) -> None:
    _register(receipts, "first", 0, 1)
    _register(receipts, "second", 1, 1)
    path = receipts / "second-1.json"
    record = json.loads(path.read_bytes())
    record["records_sha256"] = json.loads((receipts / "first-0.json").read_bytes())["records_sha256"]
    body = json.dumps(record).encode()
    path.write_bytes(body)
    confirmation.REVIEWS[path.name] = ("second", hashlib.sha256(body).hexdigest())
    with pytest.raises(ValueError, match="Repeated confirmation records"):
        confirmation.coverage()


def test_blocking_paths_keep_one_shortest_route_and_skip_completed_tasks(plan: dict[str, Any]) -> None:
    p0, p1, p2 = plan["tasks"]
    p1["depends_on"] = [p0["id"]]
    p2["status"] = "active"
    p3 = {**p2, "id": "P3", "depends_on": ["P2", "P1", "P0"]}
    p4 = {**p2, "id": "P4", "depends_on": ["P2", "P3"]}
    plan["tasks"].extend([p3, p4])
    assert summarize(plan, "P4", blocking=True)["blocking_paths"] == [
        {"path": ["P4", "P2"], "status": "active"},
        {"path": ["P4", "P3"], "status": "active"},
        {"path": ["P4", "P2", "P1"], "status": "held"},
    ]
    assert summarize(plan, "P3", blocking=True)["blocking_paths"][1] == {"path": ["P3", "P1"], "status": "held"}
    assert summarize(plan, "P0", blocking=True)["blocking_paths"] == []
    assert "blocking_paths" not in summarize(plan, "P4")
    with pytest.raises(ValueError, match="Select one task"):
        summarize(plan, blocking=True)


def test_blocking_report_separates_holds_and_dependency_ready_work(
    plan: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p0, p1, p2 = plan["tasks"]
    plan["tasks"].extend(
        [
            {**p1, "id": "P3", "status": "active"},
            {**p2, "id": "P4", "depends_on": ["P3", "P2", "P1"]},
            {**p0, "id": "outside", "status": "pending"},
        ]
    )
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    args = ["--plan", str(path), "--task", "P4", "--blocking"]
    assert main(args) == 0
    output = capsys.readouterr().out
    assert "excluding holds)  P3\n" in output
    assert "Held prerequisites  P1\n" in output
    assert main([*args, "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["available_prerequisites"] == ["P3"]
    assert report["held_prerequisites"] == ["P1"]
    p1["status"] = "complete"
    updated = summarize(plan, "P4", blocking=True)
    assert updated["available_prerequisites"] == ["P2", "P3"]
    assert updated["held_prerequisites"] == []
    assert summarize(plan, "P1", blocking=True)["available_prerequisites"] == []


def test_json_cli_selects_or_reports_missing_task(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], plan: dict[str, Any]
) -> None:
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    args = ["--plan", str(path), "--json", "--task"]
    assert main([*args, "P2"]) == 0
    assert json.loads(capsys.readouterr().out)["tasks"][0]["id"] == "P2"
    assert main([*args, "P9"]) == 1
    assert json.loads(capsys.readouterr().out) == {"errors": ["Unknown development task: P9"]}


@pytest.mark.parametrize(
    ("anchor", "replacement", "error"),
    [
        ('"release_hold": true', '"release_hold": true, "release_hold": false', "duplicate JSON key"),
        ('"status": "held"', '"status": "pending", "status": "held"', "duplicate JSON key"),
        ('"release_hold": true', '"release_hold": true, "observation": Infinity', "non-finite JSON number"),
    ],
)
def test_work_order_cli_rejects_ambiguous_raw_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], plan: dict[str, Any], anchor: str, replacement: str, error: str
) -> None:
    path = tmp_path / "plan.json"
    source = json.dumps(plan)
    assert source.count(anchor) == 1
    path.write_text(source.replace(anchor, replacement), encoding="utf-8")
    assert main(["--plan", str(path), "--json", "--task", "P2"]) == 1
    assert json.loads(capsys.readouterr().out) == {"errors": [error]}


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "utf-32"])
def test_work_order_cli_accepts_encoded_json_inputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], plan: dict[str, Any], encoding: str
) -> None:
    path = tmp_path / "plan.json"
    path.write_bytes(json.dumps(plan).encode(encoding))
    assert main(["--plan", str(path), "--json", "--task", "P2"]) == 0
    assert json.loads(capsys.readouterr().out) == summarize(plan, "P2")


@pytest.mark.parametrize("task_id", [[], 1, ""])
def test_direct_task_identifier_requires_nonempty_text(plan: dict[str, Any], task_id: Any) -> None:
    with pytest.raises(ValueError, match="Task identifier must be nonempty text"):
        summarize(plan, task_id)


@pytest.mark.parametrize("blocking", [1, None])
def test_direct_blocking_selection_requires_boolean(plan: dict[str, Any], blocking: Any) -> None:
    with pytest.raises(ValueError, match="Blocking path selection must be boolean"):
        summarize(plan, "P2", blocking=blocking)


def test_summary_requirements_are_independent_of_the_source_plan(plan: dict[str, Any]) -> None:
    result = summarize(plan, "P2")
    result["tasks"][0]["requirements"].append("R3")
    assert plan["tasks"][2]["requirements"] == ["R1", "R2"]
    plan["tasks"][2]["requirements"].clear()
    assert result["tasks"][0]["requirements"] == ["R1", "R2", "R3"]


@pytest.mark.parametrize(
    "origin",
    ["aime", "bbh", "gsm8k", "humaneval", "ifeval", "mbpp", "swe-bench", "testeval", "skillsbench", "bigcodebench"],
)
def test_development_prompt_cannot_be_relabelled(receipts: Path, origin: str) -> None:
    content = json.loads(confirmation.CONTENT.read_bytes())
    original = next(iter(content[origin].values()))
    with pytest.raises(ValueError, match="Development task content"):
        _register(receipts, "independent-variant", 0, 1, task_sha256=original)
    assert not confirmation.ENROLLMENTS


@pytest.mark.parametrize("change", ["hash", "missing", "extra", "invalid", "renamed"])
def test_content_exclusion_checks_inventory_without_results(
    receipts: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    content = json.loads(confirmation.CONTENT.read_bytes())
    assert sum(map(len, content.values())) == 370
    assert len(content["humaneval"]) == len(content["mbpp"]) == 36
    if change == "missing":
        del content["bbh"]
    elif change == "extra":
        content["aime"]["other"] = "a" * 64
    elif change == "invalid":
        content["aime"]["2025/0"] = "unknown"
    elif change == "renamed":
        content["aime"]["different"] = content["aime"].pop("2025/0")
    data = json.dumps(content).encode()
    file = receipts / "candidate.json"
    file.write_bytes(data)
    monkeypatch.setattr(confirmation, "CONTENT", file)
    if change != "hash":
        monkeypatch.setattr(confirmation, "CONTENT_SHA256", hashlib.sha256(data).hexdigest())
    with pytest.raises(ValueError):
        confirmation.coverage()


def _assert_excluded(family: str, identity: str, digest: str) -> None:
    for publisher, content in [(identity, "0" * 64), ("1" * 64, digest)]:
        pair = {"publisher_id_sha256": publisher, "task_sha256": content}
        inputs = dict.fromkeys(confirmation.ENROLLMENT_INPUTS, "2" * 64)
        with pytest.raises(ValueError, match="cannot confirm"):
            confirmation.enrollment_digest({"benchmark": family, "pairs": [pair], **inputs})


def test_publisher_controls_and_ambiguous_tests_cannot_be_enrolled() -> None:
    reports = confirmation.ROOT / "artifacts/research/2026-12-29"
    library = reports / "publisher-bigcodebench"
    controls = json.loads((library / "controls.json").read_bytes())
    native = json.loads((reports / "publisher-evalplus/controls.json").read_bytes())
    expected = (
        native["native_controls"]["tasks"]
        + controls["synthetic"]["tasks"]
        + controls["environment"]["duplicate_test_names"]
    )
    records = confirmation.publisher_reservations()
    assert sorted(key for tasks in records.values() for key in tasks) == sorted(expected)
    keys = []
    for family, tasks in records.items():
        for key, digest in tasks.items():
            identity = confirmation.publisher_digest(family, key)
            keys.append(identity)
            _assert_excluded(family, identity, digest)
    assert sorted(keys) == json.loads((library / "withhold.json").read_bytes())


def test_screened_python_study_is_disjoint_and_cannot_confirm() -> None:
    study = json.loads(confirmation.SCREENED.read_bytes())
    original = confirmation.development_tasks()
    controls = confirmation.publisher_reservations()
    assigned = study["assignments"]
    assert set(assigned) == {"humaneval", "mbpp"}
    assert len({digest for group in assigned.values() for digest in group.values()}) == 24
    for family, tasks in assigned.items():
        assert len(tasks) == 12
        assert tasks.keys().isdisjoint(original[family])
        assert tasks.keys().isdisjoint(controls[family])
        for key, digest in tasks.items():
            identity = confirmation.publisher_digest(family, key)
            _assert_excluded(family, identity, digest)


def test_procedure_study_reserves_both_suites_even_when_a_control_fails() -> None:
    allocation = json.loads(confirmation.PROCEDURE.read_bytes())
    original = confirmation.development_tasks()
    screened = json.loads(confirmation.SCREENED.read_bytes())["assignments"]
    controls = confirmation.publisher_reservations()
    assigned = allocation["assignments"]
    assert set(assigned) == {"humaneval", "mbpp"}
    assert len({digest for group in assigned.values() for digest in group.values()}) == 48
    assert "HumanEval/32" in assigned["humaneval"]
    for family, tasks in assigned.items():
        assert len(tasks) == 24
        assert set(tasks).isdisjoint(original[family])
        assert tasks.keys().isdisjoint(controls[family])
        assert tasks.keys().isdisjoint(screened[family])
        for key, digest in tasks.items():
            _assert_excluded(family, confirmation.publisher_digest(family, key), digest)


def test_metadata_reservations_do_not_claim_prompt_coverage() -> None:
    reserved, content = confirmation._exposure()
    assert len(reserved) == 479
    assert len(content) == 450
    sources = json.loads(confirmation.ENGINEERING.read_bytes())["tasks"]
    assert sum(row["partition"] == "development" for row in sources) == 12
    assert sum(row["partition"] == "holdout" for row in sources) == 11
    for row in sources:
        key = confirmation.publisher_digest("skillsbench", row["name"])
        assert (key in reserved) == (row["partition"] == "development")
    selected = json.loads(confirmation.SWE_SKILLS.read_bytes())["selected"]
    assert len(selected) == 12
    assert all(confirmation.publisher_digest("swe-skills-bench", item["task_id"]) in reserved for item in selected)


@pytest.mark.parametrize("name", ["ENGINEERING", "SWE_SKILLS", "CANDIDATES", "RESERVATIONS", "SCREENED", "PROCEDURE"])
def test_changed_allocation_cannot_remove_exclusions(
    receipts: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    altered = receipts / "changed.json"
    altered.write_bytes(b"{}")
    monkeypatch.setattr(confirmation, name, altered)
    with pytest.raises(ValueError, match="allocation changed"):
        _register(receipts, "example", 0, 1)
    with pytest.raises(ValueError, match="allocation changed"):
        confirmation.coverage()
