#!/usr/bin/env python3
"""Validate benchmark run artifacts without claiming benchmark success.

This validator performs two layers of checks on a ``artifact.json`` file:

1. A structural pass using the Draft 2020-12 schema in
   ``evaluators/benchmark_run_artifact.schema.json``. Validation reports
   JSON-Pointer paths and never retrieves external schema references.

2. A domain pass that enforces catalog/scenario cross-references, independence
   invariants, transcript/evidence file existence, and visual/context-memory
   requirements. These rules go beyond pure JSON Schema (they touch the
   filesystem and other JSON data files).

The ``validate_artifact(path, ...)`` entry point is imported by
``tests/helpers.py`` and the CI workflow. Its verdict set is stable:

- ``artifact_complete`` -- no errors
- ``artifact_incomplete`` -- domain-level problems
- ``artifact_invalid`` -- the file cannot be parsed or the root is wrong type

CLI:

    python tools/check_benchmark_artifact.py ARTIFACT_JSON
    python tools/check_benchmark_artifact.py --validate-all DIR

Exit codes: 0 complete, 1 invalid, 2 incomplete.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any, NamedTuple, NoReturn

from _source_history import resolve_version
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry
from referencing.exceptions import Unresolvable

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "evaluators" / "benchmark_run_artifact.schema.json"

HEX40 = re.compile(r"^[0-9a-f]{40}$")

# Independent checklist for the deterministic readiness runner. Other
# evaluators can use weighted scores or different pass criteria.
READINESS_CHECKS = frozenset(
    {
        "real_dataset_snapshot_resolved",
        "assigned_non_provenance_scenario",
        "independent_task_brief_present",
        "mirror_skill_file_exists",
        "agent_ready_entrypoint_exists",
        "source_hash_matches_catalog",
        "required_frontmatter_present",
        "local_markdown_links_resolve",
        "single_session_entrypoint_clean",
        "generic_workflow_schema_recorded",
    }
)

# Preserved for backward compatibility: existing callers / tests import this
# list to reason about required top-level fields. Kept in sync with the schema
# at import time (see _load_schema below).
REQUIRED_TOP_LEVEL = [
    "artifact_version",
    "artifact_kind",
    "skill_id",
    "scenario_id",
    "catalog_commit",
    "source_commit",
    "source_repo",
    "source_path",
    "runner",
    "scenario_requirements",
    "input_snapshot",
    "execution",
    "outputs",
    "metrics",
    "independence",
    "evidence",
    "objective_checks",
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite JSON number")
    if number == 0 and any(digit in "123456789" for digit in value.lower().partition("e")[0]):
        raise ValueError("JSON number underflows to zero")
    return number


def _reject_constant(value: str) -> NoReturn:
    raise ValueError("non-finite JSON number")


def load_json(path: Path) -> Any:
    """Load UTF-8 benchmark metadata with unambiguous JSON values.

    Parameters
    ----------
    path : Path
        JSON file to decode.

    Returns
    -------
    Any
        Parsed metadata using Python's JSON value types.

    Raises
    ------
    ValueError
        If decoding fails, an object repeats a key, or a number is nonfinite.
    OSError
        If the metadata cannot be read.
    """
    return _decode_json(path.read_bytes())


def _decode_json(data: bytes) -> Any:
    return json.loads(
        data.decode("utf-8"),
        object_pairs_hook=_unique_object,
        parse_float=_finite_float,
        parse_constant=_reject_constant,
    )


def _load_schema() -> dict[str, Any] | None:
    try:
        schema = load_json(SCHEMA_PATH)
    except Exception:
        return None
    if not isinstance(schema, dict):
        return None
    return schema


def resolve_artifact_path(base: Path, value: str) -> Path:
    """Resolve a path recorded in the artifact.

    Artifact evidence paths are stored as either repo-relative paths (e.g.
    ``benchmarks/.../tasks.json``) or artifact-directory-relative paths (e.g.
    ``result.json``). Try the artifact's own directory first, then the repo
    root.
    """
    path = Path(value)
    if path.is_absolute():
        return path
    local = base / path
    if local.exists():
        return local
    return ROOT / path


def non_empty_list(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(item, str) and item for item in value)


def _evidence_file(record: Path, value: str, role: str, errors: list[str]) -> Path | None:
    try:
        path = resolve_artifact_path(record.parent, value)
        if not path.is_file():
            errors.append(f"missing {role}: {value}")
        elif path.samefile(record):
            errors.append(f"{role} refers to the artifact itself: {value}")
        else:
            with path.open("rb") as stream:
                if any(block.strip() for block in iter(lambda: stream.read(65536), b"")):
                    return path
            errors.append(f"empty {role}: {value}")
    except (OSError, ValueError) as exc:
        errors.append(f"cannot read {role} {value!r}: {exc}")
    return None


def _check_scores(outputs: dict[str, Any], metrics: dict[str, Any], errors: list[str], *, readiness: bool) -> None:
    """Recompute the equal-weight pass counts used by the readiness runner."""
    for key in ("benchmark_verdict", "score_percent"):
        if key in outputs and outputs[key] != metrics.get(key):
            errors.append(f"result outputs disagree with metrics: {key}")
    if "benchmark_verdict" in metrics and metrics["benchmark_verdict"] not in ("passed", "failed"):
        errors.append("invalid benchmark_verdict")
    score = metrics.get("score_percent")
    if "score_percent" in metrics and (
        isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 100
    ):
        errors.append("invalid score_percent")
    if not readiness:
        return
    checks = outputs.get("checks")
    if not isinstance(checks, list) or not checks:
        errors.append("reported check counts require individual checks")
        return
    seen: set[str] = set()
    failed = []
    for check in checks:
        name = check.get("name") if isinstance(check, dict) else None
        if not isinstance(name, str) or not name.strip() or name in seen or type(check.get("passed")) is not bool:
            errors.append("result checks require distinct names and boolean outcomes")
            return
        seen.add(name)
        if not check["passed"]:
            failed.append(name)
    if seen != READINESS_CHECKS:
        errors.append(f"readiness checklist differs: {sorted(seen ^ READINESS_CHECKS)}")
    passed = len(checks) - len(failed)
    for key, count in (
        ("checks_total", len(checks)),
        ("checks_passed", passed),
        ("blocking_failure_count", len(failed)),
    ):
        if type(metrics.get(key)) is not int or metrics[key] != count:
            errors.append(f"{key} disagrees with result checks")
    if outputs.get("blocking_failures") != failed:
        errors.append("blocking_failures disagree with result checks")
    if metrics.get("benchmark_verdict") != ("failed" if failed else "passed"):
        errors.append("benchmark_verdict disagrees with result checks")
    if score != round(passed / len(checks) * 100, 2):
        errors.append("score_percent disagrees with result checks")


def _check_output(record: Path, artifact: dict[str, Any], errors: list[str]) -> None:
    outputs = artifact["outputs"]
    value = outputs.get("path")
    if not isinstance(value, str) or not value.strip():
        errors.append("outputs.path must identify the primary result")
        return
    path = _evidence_file(record, value, "primary output", errors)
    metrics = artifact["metrics"]
    readiness = artifact["runner"].get("tool") == "tools/create_independent_runtime_batch.py"
    if readiness and artifact["artifact_kind"] != "independent_benchmark":
        errors.append("readiness runner requires an independent benchmark record")
    scored = (
        readiness
        or artifact["artifact_kind"] == "independent_benchmark"
        and bool({"benchmark_verdict", "score_percent", "checks_passed", "checks_total"} & metrics.keys())
    )
    if path is None or (not scored and "result_sha256" not in outputs):
        return
    try:
        data = path.read_bytes()
        result = _decode_json(data)
    except (OSError, ValueError, RecursionError) as exc:
        errors.append(f"cannot read result JSON: {exc}")
        return
    if not isinstance(result, dict):
        errors.append("result JSON must be an object")
        return
    # Match the two producers. Git text checkouts may expand LF to CRLF.
    if artifact["artifact_kind"] == "provenance_check":
        data = json.dumps(result, sort_keys=True).encode()
    else:
        data = data.replace(b"\r\n", b"\n")
    if outputs.get("result_sha256") != hashlib.sha256(data).hexdigest():
        errors.append("outputs.result_sha256 missing or inconsistent with the primary result")
    if scored:
        inputs = result.get("inputs")
        if not isinstance(inputs, dict) or any(inputs.get(k) != artifact[k] for k in ("skill_id", "scenario_id")):
            errors.append("result inputs must identify the same skill and scenario")
        if json.dumps(result.get("metrics"), sort_keys=True) != json.dumps(metrics, sort_keys=True):
            errors.append("artifact metrics differ from the primary result")
        if isinstance(result.get("outputs"), dict):
            _check_scores(result["outputs"], metrics, errors, readiness=readiness)
        else:
            errors.append("scored result requires outputs")


def _scenario_index(rows: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(rows, list):
        raise ValueError("Expected scenario definitions as a list")
    index = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip():
            raise ValueError("Missing or invalid scenario ID")
        if row["id"] in index:
            raise ValueError(f"Duplicate scenario ID: {row['id']}")
        index[row["id"]] = row
    return index


def _validate_check_deltas(checks: Any, deltas: Any, required: Any, errors: list[str]) -> None:
    if not non_empty_list(checks):
        return  # The objective_checks validation reports this separately.
    if (
        not non_empty_list(required)
        or any(not name.strip() for name in required)
        or len(set(required)) != len(required)
    ):
        errors.append("token_efficiency_claim requires unique, nonblank scenario objective_checks")
    elif missing := sorted(set(required).difference(checks)):
        errors.append(f"token_efficiency_claim omitted scenario objective_checks: {missing}")
    if any(not name.strip() for name in checks):
        errors.append("token_efficiency_claim requires nonblank objective check IDs")
    if not isinstance(deltas, dict) or len(checks) != len(deltas) or set(checks) != deltas.keys():
        errors.append("quality_deltas_by_check must match every unique objective check exactly once")
        return
    for check, delta in deltas.items():
        if type(delta) not in (int, float) or delta < 0:
            errors.append(f"quality_deltas_by_check requires a nonnegative number for {check!r}")


def _pointer(parts: Iterable[str | int]) -> str:
    out = []
    for part in parts:
        text = str(part).replace("~", "~0").replace("/", "~1")
        out.append(text)
    return "/" + "/".join(out) if out else ""


# ---------------------------------------------------------------------------
# Schema validation (Draft 2020-12, offline references)
# ---------------------------------------------------------------------------


def _schema_errors(artifact: Any) -> list[str]:
    schema = _load_schema()
    if schema is None:
        return ["cannot load benchmark artifact schema; structural validation is unavailable"]
    if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
        return ["unsupported benchmark artifact schema dialect"]
    try:
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, registry=Registry())
        errors = set()
        for error in validator.iter_errors(artifact):
            if error.validator == "required" and isinstance(error.instance, dict):
                for key in error.validator_value:
                    if key not in error.instance:
                        errors.add(f"{_pointer([*error.absolute_path, key])}: missing required field")
            else:
                errors.add(f"{_pointer(error.absolute_path) or '/'}: {error.message}")
        return sorted(errors)
    except (SchemaError, Unresolvable, TypeError, ValueError, RecursionError) as exc:
        return [f"benchmark artifact schema validation unavailable: {type(exc).__name__}"]


# ---------------------------------------------------------------------------
# Domain validation
# ---------------------------------------------------------------------------


class BenchmarkRegistry(NamedTuple):
    """Catalog and scenario indexes scoped to one validation run."""

    catalog: dict[str, dict[str, Any]]
    scenarios: dict[str, dict[str, Any]]
    error: str | None = None

    @classmethod
    def load(cls, catalog: Path, scenarios: Path) -> BenchmarkRegistry:
        """Parse each file once. Never retain a registry across calls."""
        try:
            entries = load_json(catalog)
            index = {entry["id"]: entry for entry in entries}
            if len(index) != len(entries):
                raise ValueError("Duplicate catalog ID")
            return cls(index, _scenario_index(load_json(scenarios)))
        except (OSError, KeyError, TypeError, ValueError, RecursionError) as exc:
            return cls({}, {}, f"cannot load catalog/scenarios: {exc}")


class Inspection(NamedTuple):
    """Bind the verdict to the exact record and scenario used to obtain it."""

    artifact: dict[str, Any]
    validation: dict[str, Any]
    track_id: str | None = None


def validate_artifact(
    artifact_path: Path,
    catalog_path: Path | None = None,
    scenarios_path: Path | None = None,
) -> dict[str, Any]:
    """Validate the structure and evidence of one benchmark artifact.

    Parameters
    ----------
    artifact_path : Path
        Artifact JSON file and starting point for its relative evidence paths.
    catalog_path : Path or None, optional
        Catalog for checking recorded skill identities. ``None`` uses the collection catalog.
    scenarios_path : Path or None, optional
        Scenario definitions for checking IDs. ``None`` uses the collection scenarios.

    Returns
    -------
    dict
        Verdict, errors, and warnings. Verdicts are ``artifact_complete``,
        ``artifact_incomplete``, and ``artifact_invalid``.
    """
    registry = BenchmarkRegistry.load(
        catalog_path or ROOT / "data" / "skills_catalog.json",
        scenarios_path or ROOT / "data" / "benchmark_scenarios.json",
    )
    return inspect_artifact(artifact_path, registry).validation


def inspect_artifact(artifact_path: Path, registry: BenchmarkRegistry) -> Inspection:
    """Validate one record without reading it again for reporting."""
    warnings: list[str] = []
    try:
        artifact = load_json(artifact_path)
    except Exception as exc:
        return Inspection(
            {},
            {
                "verdict": "artifact_invalid",
                "errors": [f"cannot read artifact JSON: {exc}"],
                "warnings": warnings,
            },
        )
    if not isinstance(artifact, dict):
        return Inspection(
            {},
            {
                "verdict": "artifact_invalid",
                "errors": ["artifact root must be an object"],
                "warnings": warnings,
            },
        )

    # Layer 1: schema-driven structural pre-pass. Converts missing-required /
    # wrong-type problems into precise JSON-Pointer messages. We still need the
    # legacy top-level check below so that callers that skip the schema (e.g.
    # tests that run without an evaluators/ directory) still fail safely.
    errors: list[str] = []
    errors.extend(_schema_errors(artifact))

    legacy_missing = [key for key in REQUIRED_TOP_LEVEL if key not in artifact]
    for key in legacy_missing:
        msg = f"missing required field: {key}"
        if msg not in errors and f"/{key}: missing required field" not in errors:
            errors.append(msg)
    # If the artifact is missing basic fields, stop before domain checks.
    if legacy_missing:
        return Inspection(
            artifact,
            {
                "verdict": "artifact_invalid",
                "errors": errors,
                "warnings": warnings,
            },
        )
    if errors:
        # Domain checks assume schema-validated types. Malformed identifiers
        # otherwise crash dict lookups; malformed snapshots crash .get calls.
        return Inspection(artifact, {"verdict": "artifact_incomplete", "errors": errors, "warnings": warnings})

    # Layer 2: domain checks (catalog/scenarios cross-reference, evidence
    # existence on disk, independence invariants, visual/context-memory).
    if artifact.get("benchmark_status") == "passed" or artifact.get("verdict") == "passed":
        errors.append("artifact must not self-claim benchmark_status/verdict passed")

    artifact_kind = artifact.get("artifact_kind")
    if artifact_kind not in {"provenance_check", "independent_benchmark"}:
        errors.append("artifact_kind must be provenance_check or independent_benchmark")

    for key in ["catalog_commit", "source_commit"]:
        if not HEX40.fullmatch(str(artifact.get(key, ""))):
            errors.append(f"{key} must be a 40-character lowercase git SHA")

    catalog, scenarios, registry_error = registry
    if registry_error:
        errors.append(registry_error)

    claim_scenarios = scenarios
    try:
        version, historical = resolve_version(
            ROOT, catalog.get(artifact["skill_id"]), artifact["skill_id"], artifact["source_commit"]
        )
        skill = version["entry"]
        if historical:
            # A reused ID cannot establish the historical scoring contract.
            claim_scenarios = _scenario_index(version.get("scenarios", []))
            scenarios = scenarios | claim_scenarios
    except (OSError, ValueError) as exc:
        errors.append(f"source identity: {exc}")
        skill = None
    if skill:
        if historical:
            warnings.append("historical source version: this artifact does not qualify the current catalog pin")
        if artifact["source_repo"] != skill["source_repo"]:
            errors.append("source_repo does not match catalog")
        if artifact["source_path"] != skill["source_path"]:
            errors.append("source_path does not match catalog")
        if artifact["scenario_id"] not in skill["benchmark_scenarios"]:
            errors.append("scenario_id is not assigned to this skill")
    if artifact["scenario_id"] not in scenarios:
        errors.append(f"unknown scenario_id: {artifact['scenario_id']}")

    independence = artifact["independence"]
    if not isinstance(independence, dict):
        errors.append("independence must be an object")
        independence = {}
    if not independence.get("skill_content_usage"):
        errors.append("independence.skill_content_usage is required")
    if artifact_kind == "independent_benchmark":
        required_true = [
            "task_defined_outside_skill",
            "evaluator_defined_outside_skill",
            "expected_result_defined_outside_skill",
        ]
        for key in required_true:
            if independence.get(key) is not True:
                errors.append(f"independent_benchmark requires independence.{key} true")
        if independence.get("uses_exact_skill_content_for_expected_result") is not False:
            errors.append("independent_benchmark requires uses_exact_skill_content_for_expected_result false")
        scenario = scenarios.get(artifact["scenario_id"])
        if scenario and scenario.get("dataset_track_id") == "source-skill-repository":
            errors.append("source-skill-repository scenarios are provenance checks, not independent benchmarks")
    elif artifact_kind == "provenance_check":
        warnings.append(
            "provenance_check artifacts are complete evidence records but do not count as runtime benchmark passes"
        )

    runner = artifact["runner"]
    if not isinstance(runner, dict) or not all(
        runner.get(key) for key in ["timestamp_utc", "tool", "model_or_runtime"]
    ):
        errors.append("runner must include timestamp_utc, tool, and model_or_runtime")

    execution = artifact["execution"]
    if not isinstance(execution, dict) or execution.get("fresh_session") is not True:
        errors.append("execution.fresh_session must be true")
    transcript = execution.get("commands_or_transcript_path") if isinstance(execution, dict) else None
    if not isinstance(transcript, str) or not transcript:
        errors.append("execution.commands_or_transcript_path must be a path")
    else:
        _evidence_file(artifact_path, transcript, "transcript artifact", errors)
    _check_output(artifact_path, artifact, errors)

    input_snapshot = artifact["input_snapshot"]
    if not isinstance(input_snapshot, dict) or input_snapshot.get("is_real") is not True:
        errors.append("input_snapshot.is_real must be true for a complete benchmark artifact")
    if not input_snapshot.get("identifier"):
        errors.append("input_snapshot.identifier is required")

    evidence = artifact["evidence"]
    if not isinstance(evidence, dict):
        errors.append("evidence must be an object")
        evidence = {}
    artifact_paths = evidence.get("artifact_paths")
    citations_or_paths = evidence.get("citations_or_paths")
    if not non_empty_list(artifact_paths):
        errors.append("evidence.artifact_paths must be a non-empty string list")
    else:
        assert isinstance(artifact_paths, list)  # narrowed by non_empty_list
        for path in artifact_paths:
            _evidence_file(artifact_path, path, "evidence artifact", errors)
    if not non_empty_list(citations_or_paths):
        errors.append("evidence.citations_or_paths must be a non-empty string list")
    if not non_empty_list(artifact.get("objective_checks")):
        errors.append("objective_checks must be a non-empty string list")

    requirements = artifact["scenario_requirements"]
    if not isinstance(requirements, dict):
        errors.append("scenario_requirements must be an object")
        requirements = {}

    if requirements.get("visual_or_browser") is True:
        visual = evidence.get("visual")
        if not isinstance(visual, dict):
            errors.append("visual/browser artifact requires evidence.visual")
        else:
            screenshot_paths = visual.get("screenshot_paths")
            if not non_empty_list(screenshot_paths):
                errors.append("visual evidence requires screenshot_paths")
            else:
                assert isinstance(screenshot_paths, list)  # narrowed by non_empty_list
                for path in screenshot_paths:
                    _evidence_file(artifact_path, path, "visual screenshot", errors)
            if not visual.get("website_url_or_mirror"):
                errors.append("visual evidence requires website_url_or_mirror")
            if not isinstance(visual.get("viewport"), dict):
                errors.append("visual evidence requires viewport object")

    recall = requirements.get("context_memory") is True
    savings = requirements.get("token_efficiency_claim") is True
    if savings and artifact_kind != "independent_benchmark":
        errors.append("token_efficiency_claim requires an independent benchmark")
    if recall or savings:
        memory = evidence.get("context_memory")
        if not isinstance(memory, dict):
            errors.append("context/memory artifact requires evidence.context_memory")
        else:
            probes = memory.get("delayed_recall_probes")
            if recall and (not isinstance(probes, list) or not probes):
                errors.append("context/memory evidence requires delayed_recall_probes")
            before = memory.get("token_usage_before")
            after = memory.get("token_usage_after")
            delta = memory.get("quality_delta")
            if savings:
                required = claim_scenarios.get(artifact["scenario_id"], {}).get("objective_checks")
                _validate_check_deltas(
                    artifact["objective_checks"], memory.get("quality_deltas_by_check"), required, errors
                )
            if type(before) is not int or type(after) is not int or before <= 0 or after <= 0:
                errors.append("context/memory evidence requires positive integer token usage before and after")
            elif savings and after >= before:
                errors.append("token_efficiency_claim requires token_usage_after < token_usage_before")
            elif after > before and delta is None:
                errors.append("token usage increased without numeric quality_delta")
            if savings or "quality_delta" in memory:
                if isinstance(delta, bool) or not isinstance(delta, (int, float)):
                    errors.append("quality_delta must be numeric")
                elif savings and delta < 0:
                    errors.append("token_efficiency_claim requires a quality_delta of zero or better")

    verdict = "artifact_complete" if not errors else "artifact_incomplete"
    track_id = scenarios.get(artifact["scenario_id"], {}).get("dataset_track_id")
    return Inspection(artifact, {"verdict": verdict, "errors": errors, "warnings": warnings}, track_id)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _validate_all(
    directory: Path,
    catalog_path: Path,
    scenarios_path: Path,
) -> tuple[int, int, list[tuple[Path, dict[str, Any]]]]:
    artifacts = sorted(directory.rglob("artifact.json"))
    registry = BenchmarkRegistry.load(catalog_path, scenarios_path)
    failures: list[tuple[Path, dict[str, Any]]] = []
    for artifact_path in artifacts:
        result = inspect_artifact(artifact_path, registry).validation
        if result["verdict"] != "artifact_complete":
            failures.append((artifact_path, result))
    return len(artifacts), len(failures), failures


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``check_benchmark_artifact.py``.
    """
    parser = argparse.ArgumentParser(
        prog="check_benchmark_artifact.py",
        description="Validate a benchmark run artifact.",
    )
    parser.add_argument(
        "artifact",
        nargs="?",
        help="Path to benchmark run artifact JSON (omit with --validate-all).",
    )
    parser.add_argument(
        "--validate-all",
        dest="validate_all",
        metavar="DIR",
        help="Validate every artifact.json found under DIR and exit non-zero on any failure.",
    )
    parser.add_argument("--catalog", default=str(ROOT / "data" / "skills_catalog.json"))
    parser.add_argument("--scenarios", default=str(ROOT / "data" / "benchmark_scenarios.json"))
    return parser


def main(argv: list[str] | None = None) -> int:
    """Validate one artifact or recursively validate a directory of artifacts.

    Parameters
    ----------
    argv : list of str or None, optional
        Arguments excluding the executable name. ``None`` uses the process arguments.

    Returns
    -------
    int
        In single-file mode, zero, one, or two for a complete, invalid, or
        incomplete artifact, respectively. Directory mode returns one if the
        input is unavailable as a directory or two if any check fails.

    Raises
    ------
    SystemExit
        If the parser exits on help or argument errors.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    catalog_path = Path(args.catalog)
    scenarios_path = Path(args.scenarios)

    if args.validate_all:
        directory = Path(args.validate_all)
        if not directory.is_dir():
            print(f"not a directory: {directory}", file=sys.stderr)
            return 1
        total, failed, failures = _validate_all(directory, catalog_path, scenarios_path)
        if not total:
            print(f"no artifact.json records found in {directory}", file=sys.stderr)
            return 1
        if failed:
            for artifact_path, result in failures:
                print(f"{artifact_path}: {result['verdict']}", file=sys.stderr)
                for error in result["errors"]:
                    print(f"  - {error}", file=sys.stderr)
            return 2
        print(f"validated {total} benchmark/provenance artifacts")
        return 0

    if not args.artifact:
        parser.error("either ARTIFACT or --validate-all DIR is required")

    result = validate_artifact(Path(args.artifact), catalog_path, scenarios_path)
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["verdict"] == "artifact_complete":
        return 0
    return 1 if result["verdict"] == "artifact_invalid" else 2


if __name__ == "__main__":
    sys.exit(main())
