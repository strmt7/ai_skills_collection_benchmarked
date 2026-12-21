#!/usr/bin/env python3
"""Reconcile a SWE-Skills-Bench pytest verdict with an independent test inventory."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _trial_collection_manifest import validate_manifest
from _trial_collection_policy import collection_policy, excluded_directory
from _trial_protocol import relative_path
from _trial_transcript import strict_json
from transfer_benchmark_submission import MAX_MANIFEST_BYTES, plan_handoff

MAX_REPORT_BYTES = 512 * 1024
PROGRESS = re.compile(r"(.+?) ([A-Z]+)(?: \((.*)\))?[ \t]+\[[ \t]*([0-9]+)%\]")
TERMINAL = re.compile(r"=+ (.+?) in \d+(?:\.\d+)?s(?: \([0-9:]+\))? =+")


@dataclass(frozen=True, slots=True)
class Inventory:
    """Frozen runtime and console-to-JUnit case identities for one task."""

    pytest_version: str
    rootdir: str
    min_pass_rate: float
    cases: dict[str, str]
    candidate_skips: dict[str, dict[str, str]]
    collection_policy: dict[str, Any] | None


def _text(raw: bytes, limit: int = MAX_REPORT_BYTES) -> str:
    if not 0 < len(raw) <= limit:
        raise ValueError("Native evidence is empty or exceeds its size bound")
    return raw.decode("utf-8")


def _rate(value: Any) -> bool:
    return type(value) in (float, int) and 0 <= value <= 1


def _inventory(raw: bytes) -> Inventory:
    """Load either supported inventory and validate its exact skip rules."""
    value = strict_json(_text(raw))
    fields = {
        "schema_version",
        "pytest_version",
        "rootdir",
        "min_pass_rate",
        "cases",
    }
    if isinstance(value, dict) and value.get("schema_version") == 2:
        fields |= {"candidate_skips", "collection_policy"}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Expected a complete native pytest inventory")
    version, rootdir, minimum, cases = (
        value["pytest_version"],
        value["rootdir"],
        value["min_pass_rate"],
        value["cases"],
    )
    if (
        type(value["schema_version"]) is not int
        or value["schema_version"] not in (1, 2)
        or not isinstance(version, str)
        or re.fullmatch(r"\d+\.\d+\.\d+", version) is None
        or not isinstance(rootdir, str)
        or not rootdir.startswith("/")
        or not _rate(minimum)
        or not isinstance(cases, dict)
        or not 1 <= len(cases) <= 20_000
    ):
        raise ValueError("Unsupported pytest inventory profile")
    for console, xml in cases.items():
        if not _case_identity(console) or not _case_identity(xml):
            raise ValueError("Invalid console or JUnit case identity in inventory")
    if len(set(cases.values())) != len(cases):
        raise ValueError("Inventory repeats a JUnit case identity")
    skips = value.get("candidate_skips", {})
    policy = collection_policy(value["collection_policy"]) if value["schema_version"] == 2 else None
    if not isinstance(skips, dict):
        raise ValueError("Candidate skip rules must identify frozen test cases")
    for identity, rule in skips.items():
        if (
            identity not in cases.values()
            or not isinstance(rule, dict)
            or set(rule) != {"missing_file", "message"}
            or not isinstance(rule["message"], str)
            or not 0 < len(rule["message"]) <= 4096
            or not all(char.isprintable() for char in rule["message"])
        ):
            raise ValueError("Candidate skip rule is malformed or names an unknown case")
        path = relative_path(rule["missing_file"], workspace=True)
        if policy is None or any(
            excluded_directory("/".join(path.split("/")[:index]), policy)
            for index in range(1, len(path.split("/")) + 1)
        ):
            raise ValueError("Candidate skip rule refers to a path outside the capture scope")
    return Inventory(version, rootdir, minimum, cases, skips, policy)


def _case_identity(value: Any) -> bool:
    return (
        isinstance(value, str)
        and 0 < len(value) <= 4096
        and value.count("::") >= 1
        and value.strip() == value
        and all(char.isprintable() for char in value)
    )


def _console(raw: bytes, inventory: Inventory) -> dict[str, str]:
    """Convert a complete native terminal run to JUnit case identities."""
    lines = _text(raw).splitlines()
    platform = [line for line in lines if line.startswith("platform ")]
    if (
        [line for line in lines if line.startswith("rootdir: ")] != [f"rootdir: {inventory.rootdir}"]
        or len(platform) != 1
        or re.search(rf"\bpytest-{re.escape(inventory.pytest_version)}(?:,|\s|$)", platform[0]) is None
    ):
        raise ValueError("Pytest runtime profile differs from the frozen inventory")

    outcomes = {}
    collected = False
    for line in lines:
        if line.startswith("collecting ... collected"):
            collection = re.fullmatch(r"collecting \.\.\. collected (\d+) items?", line)
            if collection is None:
                raise ValueError("Console has a malformed collection report")
            if collected or collection[1] != str(len(inventory.cases)):
                raise ValueError("Console did not report the full frozen case inventory")
            collected = True
            continue
        match = PROGRESS.fullmatch(line)
        if match is None:
            if re.match(r"[^:]+\.py::.+ (?:PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS)\b", line):
                raise ValueError("Console has a malformed progress row")
            continue
        if not collected or match[2] not in {"PASSED", "FAILED", "SKIPPED"}:
            raise ValueError("Console has an unexpected progress outcome")
        identity = inventory.cases.get(match[1])
        if identity is None or identity in outcomes:
            raise ValueError("Console has an unexpected or repeated case")
        if match[3] is not None:
            rule = inventory.candidate_skips.get(identity)
            if match[2] != "SKIPPED" or rule is None or match[3] != rule["message"]:
                raise ValueError("Console reason differs from declared candidate evidence")
        outcomes[identity] = match[2].lower()
        if match[4] != str(100 * len(outcomes) // len(inventory.cases)):
            raise ValueError("Console progress differs from completed case count")
    if outcomes.keys() != set(inventory.cases.values()):
        raise ValueError("Console did not report the full frozen case inventory")

    final = TERMINAL.fullmatch(lines[-1])
    if final is None or any(TERMINAL.fullmatch(line) for line in lines[:-1]):
        raise ValueError("Console did not produce a terminal pytest summary")
    counts = {}
    for entry in final[1].split(", "):
        match = re.fullmatch(r"(\d+) (passed|failed|skipped|warnings?)", entry)
        if match is None:
            raise ValueError("Console has an unsupported terminal outcome")
        label = match[2].removesuffix("s")
        if label in counts:
            raise ValueError("Console repeated a terminal outcome")
        counts[label] = int(match[1])
    observed = Counter(outcomes.values())
    if any(counts.get(label, 0) != observed[label] for label in ("passed", "failed", "skipped")):
        raise ValueError("Console terminal counts differ from its case outcomes")
    return outcomes


def _junit(raw: bytes) -> tuple[dict[str, str], dict[str, str]]:
    """Recover individual JUnit outcomes and their native skip messages."""
    xml = _text(raw)
    if "<!DOCTYPE" in xml or "<!ENTITY" in xml:
        raise ValueError("JUnit evidence contains an unexpected XML declaration")
    root = ET.fromstring(xml)
    if root.tag != "testsuites" or len(root) != 1 or root[0].tag != "testsuite":
        raise ValueError("Expected one native pytest JUnit suite")
    suite = root[0]
    outcomes = {}
    skips = {}
    for node in suite:
        classname, name = node.get("classname", ""), node.get("name", "")
        identity = f"{classname}::{name}"
        if node.tag != "testcase" or not classname or not name or not _case_identity(identity) or identity in outcomes:
            raise ValueError("JUnit has an invalid or duplicate testcase identity")
        tags = [child.tag for child in node]
        if (
            set(tags) - {"failure", "skipped", "system-out", "system-err"}
            or any(len(child) for child in node)
            or len(tags) != len(set(tags))
            or sum(tags.count(tag) for tag in ("failure", "skipped")) > 1
        ):
            raise ValueError("JUnit testcase did not have an ordinary pass or failure")
        skip = node.find("skipped")
        if skip is not None:
            if skip.get("type") != "pytest.skip" or not skip.get("message"):
                raise ValueError("JUnit skip does not have a native pytest reason")
            outcomes[identity] = "skipped"
            skips[identity] = skip.attrib["message"]
        else:
            outcomes[identity] = "failed" if "failure" in tags else "passed"
    counts = {
        "tests": len(outcomes),
        "failures": sum(status == "failed" for status in outcomes.values()),
        "errors": 0,
        "skipped": len(skips),
    }
    if any(suite.get(label) != str(count) for label, count in counts.items()):
        raise ValueError("JUnit suite counts differ from its testcase outcomes")
    return outcomes, skips


def _submission(
    profile: Inventory,
    manifest: bytes | None,
    handoff: bytes | None,
    baseline: bytes | None,
    archive_sha256: str | None,
) -> dict[str, Any] | None:
    """Bind the submitted tree to its reconstruction when the profile requires it."""
    if profile.collection_policy is None:
        if any(value is not None for value in (manifest, handoff, baseline, archive_sha256)):
            raise ValueError("Submission evidence requires a frozen collection policy")
        return None
    if manifest is None or handoff is None:
        raise ValueError("This profile requires the complete capture and reconstruction receipt")
    if baseline is not None or archive_sha256 is not None:
        if baseline is None or archive_sha256 is None:
            raise ValueError("Full replay requires both the baseline manifest and sealed archive digest")
        plan = plan_handoff(baseline, manifest)
        if plan.submission["policy"] != profile.collection_policy:
            raise ValueError("Capture policy differs from the frozen inventory")
        plan.verify_reconstruction(handoff, archive_sha256)
        return plan.submission
    # Reconstruction receipts can include a write identity for every captured file.
    record = validate_manifest(strict_json(_text(manifest, MAX_MANIFEST_BYTES)), profile.collection_policy)
    receipt = strict_json(_text(handoff, MAX_MANIFEST_BYTES))
    expected = {
        "status": "grader_tree_rebuilt",
        "submission_manifest_sha256": hashlib.sha256(manifest).hexdigest(),
        **{key: record[key] for key in ("file_count", "directory_count", "total_bytes")},
    }
    if not isinstance(receipt, dict) or any(
        type(receipt.get(key)) is not type(value) or receipt[key] != value for key, value in expected.items()
    ):
        raise ValueError("Reconstruction receipt differs from the completed submission")
    return record


def verify_result(
    *,
    inventory: bytes,
    console: bytes,
    junit: bytes,
    publisher: bytes,
    exit_code: int,
    timed_out: bool = False,
    submission_manifest: bytes | None = None,
    handoff_result: bytes | None = None,
    expected_evidence: bytes | None = None,
    baseline_manifest: bytes | None = None,
    archive_sha256: str | None = None,
) -> dict[str, Any]:
    """Admit a publisher score from a complete, ordinary pytest run.

    Parameters
    ----------
    inventory : bytes
        Frozen test identities, runtime settings and any conditional skips.
    console : bytes
        Native pytest output with a complete terminal summary.
    junit : bytes
        Native JUnit XML with each collected outcome.
    publisher : bytes
        Original publisher verdict JSON.
    exit_code : int
        Native process status, restricted to zero or one.
    timed_out : bool
        Whether the controller ended the run at its deadline.
    submission_manifest : bytes or None
        Exact submitted-tree manifest for a schema-version-two inventory.
    handoff_result : bytes or None
        Exact reconstruction receipt for that manifest. Supply both inputs
        for a schema-version-two inventory, including when no tests skip.
    expected_evidence : bytes or None
        JSON encoding of the complete sha256 map retained independently
        from the original admission. Required to check identity across runs.
    baseline_manifest : bytes or None
        Original complete baseline capture for replay of the full reconstruction.
    archive_sha256 : str or None
        Controller digest recorded at sealing. Supply it with the baseline manifest.
        Both identities are checked inside the already digest-bound receipt.

    Returns
    -------
    dict
        Verified fraction, individual outcomes, counts and evidence digests.
        Declared candidate skips remain in the denominator.

    Raises
    ------
    ValueError
        If the completed run, case identities or original verdict disagree.
    xml.etree.ElementTree.ParseError
        If the native JUnit report contains malformed XML.
    """
    if type(exit_code) is not int or exit_code not in (0, 1) or timed_out is not False:
        raise ValueError("Native pytest did not exit with an ordinary test verdict")
    profile = _inventory(inventory)
    submission = _submission(profile, submission_manifest, handoff_result, baseline_manifest, archive_sha256)
    cases = _console(console, profile)
    xml_cases, skips = _junit(junit)
    if cases != xml_cases:
        raise ValueError("Console and JUnit individual outcomes disagree")
    submitted_paths = (
        {name.casefold() for group in ("files", "directories") for name in submission[group]}
        if skips and submission is not None
        else set()
    )
    for identity, message in skips.items():
        rule = profile.candidate_skips.get(identity)
        if (
            rule is None
            or submission is None
            or message != rule["message"]
            or rule["missing_file"].casefold() in submitted_paths
        ):
            raise ValueError("Skipped testcase lacks its declared candidate evidence")
    counts = Counter(cases.values())
    passed, failed, total = counts["passed"], counts["failed"], len(cases)
    if exit_code != int(failed != 0):
        raise ValueError("Native exit code disagrees with completed tests")
    score = passed / total
    verdict = strict_json(_text(publisher))
    if (
        not isinstance(verdict, dict)
        or verdict.get("level") != "L2"
        or verdict.get("method") != "unit_test"
        or not _rate(verdict.get("score"))
        or verdict["score"] != score
        or verdict.get("status") != ("passed" if score >= profile.min_pass_rate else "failed")
    ):
        raise ValueError("Publisher verdict differs from the native test outcomes")
    details = verdict.get("details")
    expected_counts = {"passed": passed, "failed": failed, "total": total, "skipped": len(skips), "errors": 0}
    if (
        not isinstance(details, dict)
        or any(type(details.get(key)) is not int or details[key] != count for key, count in expected_counts.items())
        or not _rate(details.get("min_pass_rate"))
        or details["min_pass_rate"] != profile.min_pass_rate
    ):
        raise ValueError("Publisher test counts or threshold differ from the frozen evidence")
    # UnitTestRunner reports the exact score and a separate three-decimal display rate.
    if "actual_pass_rate" in details:
        rate = details["actual_pass_rate"]
        if not _rate(rate) or rate != round(score, 3):
            raise ValueError("Publisher display rate differs from the native test outcomes")
    digests = {
        key: hashlib.sha256(raw).hexdigest()
        for key, raw in (
            ("inventory", inventory),
            ("console", console),
            ("junit", junit),
            ("publisher", publisher),
            ("submission_manifest", submission_manifest),
            ("handoff_result", handoff_result),
        )
        if raw is not None
    }
    if expected_evidence is not None and strict_json(_text(expected_evidence)) != digests:
        raise ValueError("Evidence differs from the retained admission")
    return {
        "status": "native_pytest_result_verified",
        **({"reconstruction_receipt_verified": True} if baseline_manifest is not None else {}),
        "score": score,
        **expected_counts,
        "case_status": cases,
        "candidate_skip_evidence": {identity: profile.candidate_skips[identity] for identity in skips},
        "sha256": digests,
    }


def _read(path: Path, limit: int = MAX_REPORT_BYTES) -> bytes:
    with path.open("rb") as stream:
        return stream.read(limit + 1)


def build_parser() -> argparse.ArgumentParser:
    """Declare the pytest inputs and optional reconstruction pair.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the native pytest result verifier.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--console", type=Path, required=True)
    parser.add_argument("--junit", type=Path, required=True)
    parser.add_argument("--publisher-result", type=Path, required=True)
    parser.add_argument("--exit-code", type=int, required=True)
    parser.add_argument("--timed-out", action="store_true")
    parser.add_argument("--submission-manifest", type=Path)
    parser.add_argument("--handoff-result", type=Path)
    parser.add_argument("--baseline-manifest", type=Path, help="Verify every reconstructed change against this capture")
    parser.add_argument("--archive-sha256", help="Digest saved by the controller when sealing the submission")
    parser.add_argument(
        "--expected-evidence", type=Path, help="Compare all inputs with the original admission's saved sha256 map"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Verify the native pytest evidence and emit its JSON result.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments, defaulting to the process argument list.

    Returns
    -------
    int
        Zero for a verified result or two when the evidence fails verification.

    Notes
    -----
    Standard output contains either the scored verification envelope or an
    unverified envelope with a null score. The process does not run pytest.
    """
    args = build_parser().parse_args(argv)
    try:
        result = verify_result(
            inventory=_read(args.inventory),
            console=_read(args.console),
            junit=_read(args.junit),
            publisher=_read(args.publisher_result),
            exit_code=args.exit_code,
            timed_out=args.timed_out,
            submission_manifest=_read(args.submission_manifest, MAX_MANIFEST_BYTES)
            if args.submission_manifest
            else None,
            handoff_result=_read(args.handoff_result, MAX_MANIFEST_BYTES) if args.handoff_result else None,
            baseline_manifest=_read(args.baseline_manifest, MAX_MANIFEST_BYTES) if args.baseline_manifest else None,
            archive_sha256=args.archive_sha256,
            expected_evidence=_read(args.expected_evidence) if args.expected_evidence is not None else None,
        )
    except (ET.ParseError, OSError, ValueError) as exc:
        print(
            json.dumps({"status": "native_pytest_result_unverified", "score": None, "error": str(exc)}, sort_keys=True)
        )
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
