"""Optional tool routing and evidence acceptance must fail visibly on drift."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import build_catalog
import pytest
import validate_agent_tool_policy as policy

from tests.helpers import ROOT


@pytest.fixture
def contract(tmp_path, monkeypatch):
    for relative in (
        "AGENTS.md",
        policy.POLICY,
        policy.WORK_ORDER,
        policy.SUBJECT_POLICY,
        ".github/workflows/offline-validation.yml",
        *policy.TOOLS.values(),
    ):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    entries = json.loads((ROOT / "data/skills_catalog.json").read_text(encoding="utf-8"))[:2]
    (tmp_path / "data/skills_catalog.json").write_text(json.dumps(entries), encoding="utf-8")
    monkeypatch.setattr(build_catalog, "ROOT", tmp_path)
    build_catalog.write_agent_ready_skills(entries)
    return tmp_path


def test_all_catalog_entrypoints_receive_optional_policy():
    result = policy.validate(ROOT)
    assert result["ok"], result["errors"]
    assert result["required_tools"] == []
    assert result["available_tools"] == list(policy.TOOLS)
    assert result["entrypoints_checked"] == len(json.loads((ROOT / "data/skills_catalog.json").read_text()))


def test_generator_preserves_optional_policy(contract):
    assert policy.validate(contract)["ok"]


@pytest.mark.parametrize(
    "field, replacement, diagnostic",
    [
        ("schema_version", True, "unsupported work order schema"),
        ("controller_mode", "parallel_development", "invalid controller_mode"),
        ("benchmark_subject_mode", "parallel_trials", "invalid benchmark_subject_mode"),
    ],
)
def test_benchmark_policy_rejects_invalid_execution_mode(contract, field, replacement, diagnostic):
    path = contract / policy.WORK_ORDER
    work_order = json.loads(path.read_text(encoding="utf-8"))
    work_order[field] = replacement
    path.write_text(json.dumps(work_order), encoding="utf-8")
    assert any(diagnostic in error for error in policy.validate(contract)["errors"])


def test_benchmark_subject_policy_link_is_required(contract):
    path = contract / "AGENTS.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(policy.SUBJECT_POLICY, "retired-policy.md"), encoding="utf-8")
    assert any(policy.SUBJECT_POLICY in error for error in policy.validate(contract)["errors"])


@pytest.mark.parametrize("name", ["caveman", "cocoindex-code-search", "crawl4ai-research"])
def test_missing_bundled_skill_is_rejected(contract, name):
    (contract / policy.TOOLS[name]).unlink()
    result = policy.validate(contract)
    assert not result["ok"]
    assert any(policy.TOOLS[name] in error for error in result["errors"])


@pytest.mark.parametrize("name", ["caveman", "cocoindex-code-search", "crawl4ai-research"])
def test_cannot_impose_mandatory_activation(contract, name):
    path = contract / policy.TOOLS[name]
    path.write_text(path.read_text().replace("mandatory: false", "mandatory: true"), encoding="utf-8")
    assert any("optional activation" in error for error in policy.validate(contract)["errors"])


@pytest.mark.parametrize("name", ["caveman", "cocoindex-code-search", "crawl4ai-research"])
def test_tool_cannot_force_activation(contract, name):
    path = contract / policy.TOOLS[name]
    path.write_text(path.read_text().replace("trigger: on_demand", "trigger: every_task"), encoding="utf-8")
    assert any("optional activation" in error for error in policy.validate(contract)["errors"])


def test_every_missing_entrypoint_is_reported(contract):
    entries = json.loads((contract / "data/skills_catalog.json").read_text())
    for entry in entries:
        (contract / entry["agent_ready_path"]).unlink()
    result = policy.validate(contract)
    assert len([error for error in result["errors"] if "policy link missing" in error]) == 2


def test_ci_cannot_drop_mandatory_gate(contract):
    path = contract / ".github/workflows/offline-validation.yml"
    path.write_text(path.read_text().replace(policy.GATE, "echo gate omitted"), encoding="utf-8")
    assert any("gate missing" in error for error in policy.validate(contract)["errors"])


@pytest.mark.parametrize("bypass", ["        if: false\n", "        continue-on-error: true\n"])
def test_ci_cannot_disable_or_ignore_mandatory_gate(contract, bypass):
    path = contract / ".github/workflows/offline-validation.yml"
    path.write_text(
        path.read_text().replace(f"        run: {policy.GATE}", bypass + f"        run: {policy.GATE}"),
        encoding="utf-8",
    )
    assert any("bypassable" in error for error in policy.validate(contract)["errors"])


def test_ci_comment_cannot_impersonate_executed_gate(contract):
    path = contract / ".github/workflows/offline-validation.yml"
    path.write_text(
        path.read_text().replace(
            f"        run: {policy.GATE}", f"        run: echo gate omitted\n        # {policy.GATE}"
        ),
        encoding="utf-8",
    )
    assert any("gate missing" in error for error in policy.validate(contract)["errors"])


def execution(root: Path, *, navigation=False, web=False):
    receipt = {
        "schema_version": 1,
        "source_root": str(root),
        "task_scope": {"broad_navigation": navigation, "web_research": web},
        "caveman": {
            "applied": True,
            "skill_sha256": hashlib.sha256((root / policy.TOOLS["caveman"]).read_bytes()).hexdigest(),
        },
    }
    path = root / "task.json"
    path.write_text(json.dumps(receipt), encoding="utf-8")
    return path, receipt


def test_exact_scope_does_not_invent_tool_executions(contract):
    path, _ = execution(contract)
    assert policy.validate_execution(contract, path) == []


def test_triggered_evidence_cannot_be_omitted(contract):
    path, _ = execution(contract, navigation=True, web=True)
    errors = policy.validate_execution(contract, path)
    assert len(errors) == 2
    assert errors[0].startswith("cocoindex_code:")
    assert errors[1].startswith("crawl4ai:")


@pytest.mark.parametrize("status,text", [(202, "x"), (200, ""), (403, "denied" * 100)])
def test_unusable_native_crawl_cannot_be_admitted(contract, status, text):
    path, receipt = execution(contract, web=True)
    result_path = contract / "native.json"
    result_path.write_text(
        json.dumps(
            {
                "url": "https://example.org/docs",
                "success": True,
                "status_code": status,
                "markdown": {"raw_markdown": text},
            }
        ),
        encoding="utf-8",
    )
    receipt["crawl4ai"] = {
        "path": str(result_path),
        "sha256": hashlib.sha256(result_path.read_bytes()).hexdigest(),
        "url": "https://example.org/docs",
        "provider_version": "test-fixture",
        "scope_reviewed": True,
    }
    path.write_text(json.dumps(receipt), encoding="utf-8")
    assert policy.validate_execution(contract, path)[0].startswith("crawl4ai:")


def test_wrong_repository_execution_receipt_is_rejected(contract):
    path, receipt = execution(contract)
    receipt["source_root"] = str(contract.parent)
    path.write_text(json.dumps(receipt), encoding="utf-8")
    assert "repository binding" in policy.validate_execution(contract, path)[0]


def test_gate_main_is_read_only_and_machine_readable(contract, capsys):
    before = (contract / "AGENTS.md").read_bytes()
    assert policy.main(["--root", str(contract), "--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["entrypoints_checked"] == 2
    assert (contract / "AGENTS.md").read_bytes() == before


def test_task_evidence_can_be_checked_before_catalog_generation(contract, capsys):
    path, _ = execution(contract)
    (contract / "data/skills_catalog.json").unlink()
    args = ["--root", str(contract), "--execution-receipt", str(path), "--json"]

    assert policy.main(args) == 0
    evidence = json.loads(capsys.readouterr().out)
    assert evidence["ok"] is True
    assert evidence["entrypoints_checked"] == 0

    assert policy.main([*args, "--check"]) == 1
    combined = json.loads(capsys.readouterr().out)
    assert any("data/skills_catalog.json" in error for error in combined["errors"])


@pytest.fixture
def linked_execution(contract):
    path, receipt = execution(contract, navigation=True, web=True)
    base = contract / ".venv/corpus"
    tree = base / "tree/tools"
    tree.mkdir(parents=True)
    source = b"def version():\n    return 42\n"
    (tree / "demo.py").write_bytes(source)
    digest = hashlib.sha256(source).hexdigest()
    manifest = {"source_root": str(contract), "files": {"tools/demo.py": {"sha256": digest, "excluded_reason": None}}}
    manifest_path = base / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    search = {
        "ok": True,
        "query": {"query": "version function", "project_root": str(base / "tree"), "paths": None},
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "response": {
            "success": True,
            "total_returned": 1,
            "offset": 0,
            "results": [
                {"file_path": "tools/demo.py", "start_line": 1, "end_line": 2, "content": source.decode(), "score": 0.8}
            ],
        },
        "source_checks": [{"path": "tools/demo.py", "sha256": digest, "source_span_verified": True}],
    }
    search_path = contract / "search.json"
    search_path.write_text(json.dumps(search), encoding="utf-8")
    crawl = {
        "url": "https://example.org/docs",
        "success": True,
        "status_code": 200,
        "markdown": {"raw_markdown": "Independent test document. " * 8},
    }
    crawl_path = contract / "native.json"
    crawl_path.write_text(json.dumps(crawl), encoding="utf-8")
    receipt["cocoindex_code"] = {
        "path": str(search_path),
        "sha256": hashlib.sha256(search_path.read_bytes()).hexdigest(),
        "corpus": str(base),
    }
    receipt["crawl4ai"] = {
        "path": str(crawl_path),
        "sha256": hashlib.sha256(crawl_path.read_bytes()).hexdigest(),
        "url": crawl["url"],
        "provider_version": "test-fixture",
        "scope_reviewed": True,
    }
    path.write_text(json.dumps(receipt), encoding="utf-8")
    return path, receipt, base


def test_linked_evidence_contract_accepts_matching_source_and_native_result(contract, linked_execution):
    path, _, _ = linked_execution
    assert policy.validate_execution(contract, path) == []


@pytest.mark.parametrize(
    ("limit", "error"),
    [
        (6, None),
        (5, "exceeded the limit"),
        (0, "invalid query result limit"),
        (21, "invalid query result limit"),
        (True, "invalid query result limit"),
    ],
)
def test_task_receipt_uses_bounded_native_request_limit(contract, linked_execution, limit, error):
    path, receipt, _ = linked_execution
    search_path = Path(receipt["cocoindex_code"]["path"])
    search = json.loads(search_path.read_bytes())
    search["query"]["limit"] = limit
    search["response"]["results"] *= 6
    search["response"]["total_returned"] = 6
    search["source_checks"] *= 6
    search_path.write_text(json.dumps(search), encoding="utf-8")
    receipt["cocoindex_code"]["sha256"] = hashlib.sha256(search_path.read_bytes()).hexdigest()
    path.write_text(json.dumps(receipt), encoding="utf-8")

    errors = policy.validate_execution(contract, path)
    if error is None:
        assert errors == []
    else:
        assert len(errors) == 1
        assert error in errors[0]


def test_changed_indexed_source_is_rejected(contract, linked_execution):
    path, _, base = linked_execution
    (base / "tree/tools/demo.py").write_bytes(b"different source\n")
    assert "differs from its source binding" in policy.validate_execution(contract, path)[0]


def test_both_altered_evidence_digests_are_reported(contract, linked_execution):
    path, receipt, _ = linked_execution
    for name in ("cocoindex_code", "crawl4ai"):
        Path(receipt[name]["path"]).write_text("{}", encoding="utf-8")
    errors = policy.validate_execution(contract, path)
    assert len(errors) == 2
    assert all("digest mismatch" in error for error in errors)


def test_redirected_crawl_cannot_admit_a_different_document(contract, linked_execution):
    path, receipt, _ = linked_execution
    result_path = Path(receipt["crawl4ai"]["path"])
    raw = json.loads(result_path.read_bytes())
    raw["redirected_url"] = "https://example.org/different-document"
    result_path.write_text(json.dumps(raw), encoding="utf-8")
    receipt["crawl4ai"]["sha256"] = hashlib.sha256(result_path.read_bytes()).hexdigest()
    path.write_text(json.dumps(receipt), encoding="utf-8")
    assert policy.validate_execution(contract, path)[0].startswith("crawl4ai:")


@pytest.mark.parametrize("change", [None, "browser-redirect", "digest-mismatch"])
def test_linked_browser_observations_bound_to_the_native_result(contract, linked_execution, change):
    path, receipt, _ = linked_execution
    crawl = receipt["crawl4ai"]
    metadata = contract / "capture-metadata.json"
    final = "https://example.org/other" if change == "browser-redirect" else crawl["url"]
    metadata.write_text(
        json.dumps(
            {
                "native_result_sha256": "0" * 64 if change == "digest-mismatch" else crawl["sha256"],
                "intended_url": crawl["url"],
                "provider_version": crawl["provider_version"],
                "eligible_for_scope_review": True,
                "browser_observations": [{"navigator_webdriver": True, "final_page_url": final}],
            }
        ),
        encoding="utf-8",
    )
    crawl["metadata"] = {"path": str(metadata), "sha256": hashlib.sha256(metadata.read_bytes()).hexdigest()}
    path.write_text(json.dumps(receipt), encoding="utf-8")
    errors = policy.validate_execution(contract, path)
    if change is None:
        assert errors == []
    else:
        assert errors[0].startswith("crawl4ai: capture metadata disagrees")


def test_successful_crawl_for_wrong_url_is_rejected(contract, linked_execution):
    path, receipt, _ = linked_execution
    receipt["crawl4ai"]["url"] = "https://example.org/wrong-document"
    path.write_text(json.dumps(receipt), encoding="utf-8")
    assert policy.validate_execution(contract, path)[0].startswith("crawl4ai:")


def test_source_index_for_another_repository_is_rejected(contract, linked_execution):
    path, receipt, _ = linked_execution
    receipt["cocoindex_code"]["corpus"] = str(contract.parent)
    path.write_text(json.dumps(receipt), encoding="utf-8")
    assert "outside this repository" in policy.validate_execution(contract, path)[0]


def test_optional_receipt_validates_only_selected_tools(contract):
    path, receipt = execution(contract)
    receipt["schema_version"] = 2
    del receipt["task_scope"]
    for _ in range(2):
        path.write_text(json.dumps(receipt), encoding="utf-8")
        assert policy.validate_execution(contract, path) == []
        receipt.pop("caveman", None)


@pytest.mark.parametrize("key", ["caveman", "cocoindex_code", "crawl4ai", "unknown", "task_scope"])
def test_optional_receipt_cannot_ignore_invalid_claims(contract, key):
    path, _ = execution(contract)
    receipt = {"schema_version": 2, "source_root": str(contract), key: {}}
    path.write_text(json.dumps(receipt), encoding="utf-8")
    assert policy.validate_execution(contract, path)


@pytest.mark.parametrize("selected", ["cocoindex_code", "crawl4ai"])
def test_single_provider_receipt_needs_no_other_tools(contract, linked_execution, selected):
    path, receipt, _ = linked_execution
    task = {"schema_version": 2, "source_root": str(contract), selected: receipt[selected]}
    path.write_text(json.dumps(task), encoding="utf-8")
    assert policy.validate_execution(contract, path) == []
    task[selected]["sha256"] = "0" * 64
    path.write_text(json.dumps(task), encoding="utf-8")
    assert policy.validate_execution(contract, path)


def test_entrypoint_cannot_turn_optional_tools_into_requirements(contract):
    entry = json.loads((contract / "data/skills_catalog.json").read_text())[0]
    path = contract / entry["agent_ready_path"]
    path.write_text(path.read_text(encoding="utf-8").replace("are optional.", "are mandatory."), encoding="utf-8")
    assert any(entry["agent_ready_path"] in error for error in policy.validate(contract)["errors"])


def test_linked_parent_inside_checkout_is_rejected(contract):
    directory = contract / ".agents"
    target = directory.rename(contract / "other")
    try:
        directory.symlink_to(target, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Cannot create a directory link on this host: {exc}")
    assert any("external or linked" in error for error in policy.validate(contract)["errors"])
