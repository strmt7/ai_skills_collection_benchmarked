"""Verify the Python inventory overlay and its recorded qualification."""

import hashlib
import json

from helpers import ROOT

OVERLAY = ROOT / (
    "included/repaired/skills/by-category/documents-spreadsheets-presentations/"
    "reddit-verified-gtm-registry/docs-from-code-python-inventory"
)
EVIDENCE = ROOT / "artifacts/repaired-skill-readiness/docs-from-code-python-inventory-v1"
MIRROR = ROOT / (
    "included/skills/by-category/documents-spreadsheets-presentations/reddit-verified-gtm-registry/docs-from-code"
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def test_overlay_preserves_upstream_and_binds_evidence():
    repair = json.loads((OVERLAY / "repair.json").read_text(encoding="utf-8"))
    assert (OVERLAY / "provenance/original.SKILL.md").read_bytes() == canonical(MIRROR / "SKILL.md")
    assert (OVERLAY / "provenance/upstream.README.md").read_bytes() == canonical(MIRROR / "README.md")
    assert repair["original_skill_sha256"] == digest(OVERLAY / "provenance/original.SKILL.md")
    assert repair["model_performance_claim"] is False
    assert set(repair["evidence_sha256"]) == {
        "cases.json",
        "linux-313-result.json",
        "qualification.json",
        "reproduce.py",
        "requirements-linux.txt",
        "requirements-windows.txt",
        "requirements.in",
        "sources.json",
        "test_inventory.py",
        "win-311-result.json",
        "win-312-result.json",
        "win-313-result.json",
        "win-314-result.json",
    }
    for path, expected in repair["overlay_sha256"].items():
        assert digest(OVERLAY / path) == expected, path
    for path, expected in repair["evidence_sha256"].items():
        assert digest(EVIDENCE / path) == expected, path


def test_recorded_runs_bind_inputs_and_keep_scope_explicit():
    qualification = json.loads((EVIDENCE / "qualification.json").read_text(encoding="utf-8"))
    cases = json.loads((EVIDENCE / "cases.json").read_text(encoding="utf-8"))["cases"]
    assert len(cases) == len(set(cases)) == qualification["cases"] == 25
    assert "test_prior_independent_five_case_controls" in cases
    assert "test_selected_candidates_agree_with_real_framework_route_tables" in cases
    environments = {
        "win-311": ("Windows", "3.11"),
        "win-312": ("Windows", "3.12"),
        "win-313": ("Windows", "3.13"),
        "win-314": ("Windows", "3.14"),
        "linux-313": ("Linux", "3.13"),
    }
    assert len(qualification["runs"]) == len(environments)
    assert {row["name"] for row in qualification["runs"]} == set(environments)
    for entry in qualification["runs"]:
        path = EVIDENCE / f"{entry['name']}-result.json"
        assert digest(path) == entry["result_sha256"]
        result = json.loads(path.read_text(encoding="utf-8"))
        assert result["status"] == "passed"
        assert result["platform"] == entry["platform"]
        assert result["python"] == entry["python"]
        platform, minor = environments[entry["name"]]
        assert result["platform"] == platform
        assert result["python"].startswith(minor + ".")
        assert result["versions"] == qualification["versions"]
        assert result["pytest_returncode"] == 0
        assert result["test_cases"] == 25
        expected_skips = ["test_generic_type_parameters_are_retained"] if minor == "3.11" else []
        assert result["skipped_cases"] == expected_skips
        assert result["passed_cases"] + len(expected_skips) == result["test_cases"]
        assert result["passed_cases"] == entry["passed"]
        assert result["skipped_cases"] == entry["skipped"]
        assert not result["failed_cases"] and not result["error_cases"]
        lock = "requirements-windows.txt" if platform == "Windows" else "requirements-linux.txt"
        required = [
            OVERLAY / "scripts/inventory.py",
            EVIDENCE / "test_inventory.py",
            EVIDENCE / "cases.json",
            EVIDENCE / "reproduce.py",
            EVIDENCE / lock,
            ROOT / "benchmarks/dependency-regressions/docs_from_code_fixture.py",
            ROOT / "benchmarks/dependency-regressions/docs_from_code_controls.py",
        ]
        assert set(result["inputs_sha256"]) == {path.relative_to(ROOT).as_posix() for path in required}
        for name, expected in result["inputs_sha256"].items():
            assert digest(ROOT / name) == expected, name
        assert result["target_project_imported_by_inventory"] is False
        assert result["owned_runtime_fixture_executed"] is True
        assert result["graphify_executed"] is False
        assert result["typescript_fallback_tested"] is False
        assert result["agent_performance_tested"] is False
