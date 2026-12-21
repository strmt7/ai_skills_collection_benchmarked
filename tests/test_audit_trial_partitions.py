import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import audit_trial_partitions as target
import pytest


@pytest.mark.parametrize("module", ["audit_trial_partitions", "_trial_summary"])
def test_data_modules_do_not_load_trial_scoring(module):
    tools = Path(__file__).resolve().parents[1] / "tools"
    code = (
        f"import importlib, sys; importlib.import_module({module!r}); "
        "assert 'summarize_multi_task_trials' not in sys.modules; "
        "assert 'summarize_agent_trials' not in sys.modules"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=tools, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr


def make_entry(root, task_id, partition, inputs, groups, *, brief=None, template="<TASK_BRIEF>"):
    protocol = {
        "task": {"id": task_id, "partition": partition, "brief": brief or f"Repair {task_id}", "files": list(inputs)},
        "prompt_template": template,
        "input_sha256": inputs,
    }
    raw = json.dumps(protocol).encode()
    name = f"{partition}-{task_id}.json"
    (root / name).write_bytes(raw)
    return {
        "id": task_id,
        "partition": partition,
        "protocol": name,
        "protocol_sha256": hashlib.sha256(raw).hexdigest(),
        "groups": groups,
    }


def write_manifest(root, entries, version=1):
    path = root / "manifest.json"
    path.write_text(json.dumps({"schema_version": version, "tasks": entries}), encoding="utf-8")
    return path


def make_candidate(root, task_id, source_hash, groups):
    record = {"repository": "owner/repository", "commit": "1" * 40, "path": "src/source.py", "sha256": source_hash}
    raw = json.dumps(record).encode()
    name = f"{task_id}-source.json"
    (root / name).write_bytes(raw)
    return {
        "kind": "candidate",
        "id": task_id,
        "partition": "development",
        "source_record": name,
        "source_record_sha256": hashlib.sha256(raw).hexdigest(),
        "groups": groups,
    }


def test_actual_development_manifest_is_incomplete():
    manifest = (
        Path(__file__).resolve().parents[1] / "benchmarks/agent-effectiveness/development/partition-manifest.json"
    )
    report = target.audit(manifest)
    assert (report["development_tasks"], report["development_candidates"], report["holdout_tasks"]) == (4, 3, 0)
    assert report["status"] == "incomplete"
    assert report["potential_overlaps"] == []


def test_renamed_and_reordered_subset_is_reported(tmp_path):
    left = make_entry(tmp_path, "dev", "development", {"a": "a" * 64, "b": "b" * 64}, ["dev-source"])
    right = make_entry(tmp_path, "held", "holdout", {"renamed": "b" * 64}, ["other-source"])
    report = target.audit(write_manifest(tmp_path, [left, right]))
    assert report["status"] == "overlap"
    assert report["potential_overlaps"] == [
        {"development_id": "dev", "holdout_id": "held", "reasons": ["input_content_subset"]}
    ]


def test_declared_group_catches_different_protocol_and_inputs(tmp_path):
    left = make_entry(tmp_path, "dev", "development", {"a": "a" * 64}, ["same-issue"])
    right = make_entry(tmp_path, "held", "holdout", {"b": "b" * 64}, ["same-issue"])
    report = target.audit(write_manifest(tmp_path, [right, left]))
    assert report["potential_overlaps"][0]["reasons"] == ["shared_declared_group"]


def test_distinct_inputs_still_require_independent_review(tmp_path):
    left = make_entry(tmp_path, "dev", "development", {"a": "a" * 64}, ["one"])
    right = make_entry(tmp_path, "held", "holdout", {"b": "b" * 64}, ["two"])
    report = target.audit(write_manifest(tmp_path, [left, right]))
    assert report["status"] == "review_required"
    assert report["potential_overlaps"] == []


def test_same_id_and_task_cannot_be_hidden_by_new_protocol_metadata(tmp_path):
    left = make_entry(tmp_path, "same", "development", {"a": "a" * 64}, ["one"])
    right = make_entry(tmp_path, "same", "holdout", {"a": "a" * 64}, ["two"])
    reasons = target.audit(write_manifest(tmp_path, [left, right]))["potential_overlaps"][0]["reasons"]
    assert reasons == ["same_task_id", "same_declared_task", "same_declared_workspace", "input_content_subset"]


@pytest.mark.parametrize("groups", [[], [""], [" a "], ["x", "x"], [True]])
def test_malformed_groups_are_rejected(tmp_path, groups):
    entry = make_entry(tmp_path, "dev", "development", {"a": "a" * 64}, groups)
    with pytest.raises(ValueError, match="source groups"):
        target.audit(write_manifest(tmp_path, [entry]))


def test_protocol_hash_and_identity_are_verified(tmp_path):
    entry = make_entry(tmp_path, "dev", "development", {"a": "a" * 64}, ["one"])
    changed = copy.deepcopy(entry)
    changed["id"] = "another"
    with pytest.raises(ValueError, match="identity"):
        target.audit(write_manifest(tmp_path, [changed]))
    (tmp_path / entry["protocol"]).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="digest"):
        target.audit(write_manifest(tmp_path, [entry]))


def test_duplicate_keys_and_duplicate_ids_are_rejected(tmp_path):
    entry = make_entry(tmp_path, "dev", "development", {"a": "a" * 64}, ["one"])
    with pytest.raises(ValueError, match="Duplicate task ID"):
        target.audit(write_manifest(tmp_path, [entry, entry]))
    path = tmp_path / "duplicate.json"
    path.write_text('{"schema_version":1,"schema_version":1,"tasks":[]}', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate JSON key"):
        target.audit(path)


def test_candidate_pinned_source_detects_renamed_holdout_input(tmp_path):
    candidate = make_candidate(tmp_path, "candidate", "a" * 64, ["development-issue"])
    holdout = make_entry(tmp_path, "held", "holdout", {"renamed.py": "a" * 64, "other.py": "b" * 64}, ["other"])
    holdout["kind"] = "protocol"
    report = target.audit(write_manifest(tmp_path, [candidate, holdout], version=2))
    assert report["development_candidates"] == 1
    assert report["potential_overlaps"] == [
        {"development_id": "candidate", "holdout_id": "held", "reasons": ["input_content_subset"]}
    ]


def test_candidate_group_detects_related_issue_with_different_content(tmp_path):
    candidate = make_candidate(tmp_path, "candidate", "a" * 64, ["same-issue"])
    holdout = make_entry(tmp_path, "held", "holdout", {"other.py": "b" * 64}, ["same-issue"])
    holdout["kind"] = "protocol"
    report = target.audit(write_manifest(tmp_path, [candidate, holdout], version=2))
    assert report["potential_overlaps"][0]["reasons"] == ["shared_declared_group"]


def test_candidate_must_be_development_and_record_digest_is_verified(tmp_path):
    candidate = make_candidate(tmp_path, "candidate", "a" * 64, ["one"])
    wrong_partition = {**candidate, "partition": "holdout"}
    with pytest.raises(ValueError, match="must be development"):
        target.audit(write_manifest(tmp_path, [wrong_partition], version=2))
    (tmp_path / candidate["source_record"]).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Source record digest mismatch"):
        target.audit(write_manifest(tmp_path, [candidate], version=2))


@pytest.mark.parametrize(
    "field,value", [("commit", "bad"), ("repository", "not-a-repo"), ("sha256", "bad"), ("path", "")]
)
def test_candidate_requires_pinned_source_identity(tmp_path, field, value):
    candidate = make_candidate(tmp_path, "candidate", "a" * 64, ["one"])
    source = tmp_path / candidate["source_record"]
    record = json.loads(source.read_text(encoding="utf-8"))
    record[field] = value
    raw = json.dumps(record).encode()
    source.write_bytes(raw)
    candidate["source_record_sha256"] = hashlib.sha256(raw).hexdigest()
    with pytest.raises(ValueError, match="pinned source identity"):
        target.audit(write_manifest(tmp_path, [candidate], version=2))


def test_same_effective_prompt_with_distinct_workspaces_is_visible(tmp_path):
    left = make_entry(tmp_path, "dev", "development", {"a": "a" * 64}, ["a"], brief="Repair\r\nthe behavior")
    right = make_entry(
        tmp_path, "held", "holdout", {"b": "b" * 64}, ["b"], brief="the behavior", template="Repair\n<TASK_BRIEF>"
    )
    report = target.audit(write_manifest(tmp_path, [left, right]))
    assert report["status"] == "overlap"
    assert report["potential_overlaps"] == [
        {"development_id": "dev", "holdout_id": "held", "reasons": ["same_effective_prompt"]}
    ]
    assert "the behavior" not in json.dumps(report)


def test_partial_intersection_after_rename_is_visible(tmp_path):
    left = make_entry(tmp_path, "dev", "development", {"a": "a" * 64, "b": "b" * 64}, ["a"])
    right = make_entry(tmp_path, "held", "holdout", {"copy": "a" * 64, "c": "c" * 64}, ["b"])
    report = target.audit(write_manifest(tmp_path, [left, right]))
    assert report["status"] == "overlap"
    assert report["potential_overlaps"][0]["reasons"] == ["shared_input_content"]
    assert "a" * 64 not in json.dumps(report)


def test_holdout_dependence_is_separate_from_development_exposure(tmp_path):
    dev = make_entry(tmp_path, "dev", "development", {"a": "a" * 64}, ["dev"])
    first = make_entry(tmp_path, "first", "holdout", {"b": "b" * 64}, ["family"])
    second = make_entry(tmp_path, "second", "holdout", {"copy": "b" * 64}, ["family"])
    third = make_entry(tmp_path, "third", "holdout", {"c": "c" * 64}, ["other"])
    report = target.audit(write_manifest(tmp_path, [dev, first, second, third]))
    assert report["status"] == "overlap"
    assert report["potential_overlaps"] == []
    assert report["within_holdout_overlaps"] == [
        {"holdout_ids": ["first", "second"], "reasons": ["shared_declared_group", "input_content_subset"]}
    ]
    incomplete = target.audit(write_manifest(tmp_path, [first, second]))
    assert incomplete["status"] == "incomplete"
    assert incomplete["within_holdout_overlaps"] == report["within_holdout_overlaps"]


def test_cli_summarizes_every_match_without_printing_private_data(tmp_path, capsys):
    entries = [
        make_entry(tmp_path, f"private-{i}", partition, {"private.py": "d" * 64}, ["private-source"])
        for i, partition in enumerate(("holdout", "development", "holdout", "development", "holdout"))
    ]
    path = write_manifest(tmp_path, entries)
    private = target.audit(path)
    assert len(private["potential_overlaps"]) == 6
    assert len(private["within_holdout_overlaps"]) == 3
    for limit in (None, 0, 1, 10):
        options = [] if limit is None else ["--example-limit", str(limit)]
        assert target.main(["--manifest", str(path), *options]) == 0
        captured = capsys.readouterr()
        assert not captured.err
        assert "private" not in captured.out
        assert "d" * 64 not in captured.out
        report = json.loads(captured.out)
        assert report["status"] == private["status"] == "overlap"
        assert report["manifest_sha256"] == private["manifest_sha256"]
        for key, count, first in (("potential_overlaps", 6, [2, 1]), ("within_holdout_overlaps", 3, [1, 3])):
            group = report[key]
            assert group["matching_pairs"] == count
            assert group["reason_counts"] == dict.fromkeys(
                ["shared_declared_group", "same_declared_workspace", "input_content_subset"], count
            )
            assert len(group["examples"]) == min(count, limit or 0)
            if limit:
                assert group["examples"][0]["manifest_rows"] == first
                assert group["examples"][0]["reasons"] == private[key][0]["reasons"]


@pytest.mark.parametrize("case", ["missing_manifest", "missing_record", "invalid_json", "too_deep"])
def test_cli_errors_do_not_echo_filesystem_or_manifest_data(tmp_path, capsys, case):
    path = tmp_path / "private-manifest.json"
    if case == "missing_record":
        entry = make_entry(tmp_path, "private-task", "development", {"a": "a" * 64}, ["one"])
        (tmp_path / entry["protocol"]).unlink()
        path = write_manifest(tmp_path, [entry])
    elif case == "invalid_json":
        path.write_text("private-input", encoding="utf-8")
    elif case == "too_deep":
        path.write_text("[" * 4000 + "]" * 4000, encoding="utf-8")
    assert target.main(["--manifest", str(path)]) == 1
    captured = capsys.readouterr()
    assert not captured.err
    assert "private" not in captured.out
    assert tmp_path.name not in captured.out
    assert json.loads(captured.out)["ok"] is False


@pytest.mark.parametrize("value", ["-1", "101", "private-value"])
def test_cli_refuses_invalid_example_limits_without_echoing_arguments(capsys, value):
    with pytest.raises(SystemExit) as exc:
        target.main(["--manifest", "private-manifest", "--example-limit", value])
    assert exc.value.code == 2
    assert "private" not in capsys.readouterr().err


def test_counts_include_reasons_that_first_appear_after_example_limit(tmp_path):
    entries = [
        make_entry(tmp_path, "same", "development", {"a": "a" * 64}, ["family"]),
        make_entry(tmp_path, "other", "holdout", {"b": "b" * 64}, ["family"]),
        make_entry(tmp_path, "same", "holdout", {"a": "a" * 64}, ["independent"]),
    ]
    report = target.audit(write_manifest(tmp_path, entries), example_limit=1)
    group = report["potential_overlaps"]
    assert group["matching_pairs"] == 2
    assert group["examples"] == [{"manifest_rows": [1, 2], "reasons": ["shared_declared_group"]}]
    assert group["reason_counts"] == {
        "shared_declared_group": 1,
        "same_task_id": 1,
        "same_declared_task": 1,
        "same_declared_workspace": 1,
        "input_content_subset": 1,
    }


@pytest.mark.parametrize("limit", [True, -1, 101, 2.5])
def test_summary_api_rejects_invalid_limits_before_reading(tmp_path, limit):
    with pytest.raises(ValueError, match="Example limit"):
        target.audit(tmp_path / "absent", example_limit=limit)


@pytest.mark.parametrize("limit", [None, 0, 3, 100])
def test_indexed_report_matches_exhaustive_comparison(tmp_path, limit):
    """Cover interleaved rows, repeated keys, subsets, shared prompts and candidates."""
    entries = []
    for i in range(24):
        partition = "holdout" if i % 3 else "development"
        inputs = {f"file-{i}": f"{i % 7:064x}"}
        if i % 4:
            inputs["extra"] = f"{(i + 2) % 7:064x}"
        entry = make_entry(
            tmp_path, f"task-{i}", partition, inputs, [f"group-{i % 5}", f"family-{i % 8}"], brief=f"Job {i % 6}"
        )
        entries.append(dict(entry, kind="protocol"))
    entries.append(make_candidate(tmp_path, "task-1", f"{3:064x}", ["group-4"]))
    path = write_manifest(tmp_path, entries, version=2)
    indexed = target.audit(path, example_limit=limit)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(target, "_candidate_pairs", exhaustive_pairs)
        assert indexed == target.audit(path, example_limit=limit)


def exhaustive_pairs(left, holdout, index, *, within):
    for task in left:
        for other in holdout:
            if not within or task["row"] < other["row"]:
                yield task, other


def test_disjoint_tasks_skip_pair_scoring(tmp_path, monkeypatch):
    entries = [
        make_entry(tmp_path, str(i), "holdout" if i % 2 else "development", {"input": f"{i:064x}"}, [str(i)])
        for i in range(40)
    ]

    def unexpected_pair(*_args):
        pytest.fail("No shared declarations")

    monkeypatch.setattr(target, "_overlap_reasons", unexpected_pair)
    assert target.audit(write_manifest(tmp_path, entries))["status"] == "review_required"


def holdout_fixture(root):
    development = make_entry(root, "private-dev", "development", {"d": "d" * 64}, ["dev"])
    first = make_entry(root, "private-a", "holdout", {"a": "a" * 64}, ["a"])
    second = make_entry(root, "private-b", "holdout", {"b": "b" * 64}, ["b"])
    manifest = write_manifest(root, [development, first, second])
    plan = root / "plans/private.json"
    plan.parent.mkdir()
    rows = [
        {
            "id": item["id"],
            "protocol": "../" + item["protocol"],
            "protocol_sha256": item["protocol_sha256"],
            "trials": "private-trials/" + item["id"],
        }
        for item in (second, first)
    ]
    plan.write_text(json.dumps({"schema_version": 1, "tasks": rows}), encoding="utf-8")
    return manifest, plan


def test_bind_all_holdouts_before_collecting_results(tmp_path, capsys):
    manifest, plan = holdout_fixture(tmp_path)
    assert target.main(["--manifest", str(manifest), "--holdout-plan", str(plan)]) == 0
    captured = capsys.readouterr()
    assert not captured.err and "private" not in captured.out
    report = json.loads(captured.out)
    assert report["status"] == "review_required"
    assert report["plan_sha256"] == hashlib.sha256(plan.read_bytes()).hexdigest()
    assert report["holdout_tasks"] == 2
    assert "plan_sha256" not in target.audit(manifest)


@pytest.mark.parametrize("change", ["omitted", "extra", "duplicate", "swapped", "file", "rehash", "schema"])
def test_holdout_plan_drift_is_private(tmp_path, change, capsys):
    manifest, plan = holdout_fixture(tmp_path)
    payload = json.loads(plan.read_bytes())
    rows = payload["tasks"]
    if change == "omitted":
        rows.pop()
    elif change == "extra":
        dev = json.loads(manifest.read_bytes())["tasks"][0]
        rows.append(
            dict(rows[0], id=dev["id"], protocol="../" + dev["protocol"], protocol_sha256=dev["protocol_sha256"])
        )
    elif change == "duplicate":
        rows.append(rows[0])
    elif change == "swapped":
        rows[0]["id"], rows[1]["id"] = rows[1]["id"], rows[0]["id"]
    elif change == "file":
        rows[0]["protocol"] = rows[1]["protocol"]
    elif change == "rehash":
        source = (plan.parent / rows[0]["protocol"]).read_bytes() + b"\n"
        (plan.parent / "private-copy.json").write_bytes(source)
        rows[0].update(protocol="private-copy.json", protocol_sha256=hashlib.sha256(source).hexdigest())
    else:
        payload["schema_version"] = True
    plan.write_text(json.dumps(payload), encoding="utf-8")
    assert target.main(["--manifest", str(manifest), "--holdout-plan", str(plan)]) == 1
    captured = capsys.readouterr()
    assert not captured.err and "private" not in captured.out
    error = json.loads(captured.out)
    assert error["ok"] is False
    if change in {"omitted", "extra", "swapped", "rehash"}:
        assert "holdout IDs" in error["error"]


def test_holdout_plan_change_during_preflight_is_rejected(tmp_path, monkeypatch):
    manifest, plan = holdout_fixture(tmp_path)
    read = target.read_plan

    def change_after_read(path):
        result = read(path)
        path.write_bytes(path.read_bytes() + b" ")
        return result

    monkeypatch.setattr(target, "read_plan", change_after_read)
    with pytest.raises(ValueError, match="changed during verification"):
        target.audit(manifest, holdout_plan=plan)


def test_matching_plan_does_not_clear_overlap(tmp_path):
    manifest, plan = holdout_fixture(tmp_path)
    payload = json.loads(manifest.read_bytes())
    payload["tasks"][0]["groups"] = payload["tasks"][1]["groups"]
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    assert target.audit(manifest, holdout_plan=plan)["status"] == "overlap"
