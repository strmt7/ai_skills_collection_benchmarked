"""Validate TestEval calibration evidence and independent pytest outcomes."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, NamedTuple
from xml.etree import ElementTree

from _trial_transcript import strict_json
from defusedxml import ElementTree as SafeXML
from defusedxml.common import DefusedXmlException

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "artifacts/research/2026-11-25/testeval-grader-calibration"
LIMIT = 2 * 1024 * 1024
DIGEST = re.compile(r"[a-f0-9]{64}")
COVERAGE = re.compile(r"^Average Line Coverage: ([^,\n]+), Average Branch Coverage: ([^\n]+)$", re.MULTILINE)
OUTCOMES = {"failure": "failures", "error": "errors", "skipped": "skipped"}
CASE_METADATA = {"properties", "system-out", "system-err"}


def read_evidence(path: Path) -> bytes:
    """Read a bounded, nonempty native evidence file.

    Parameters
    ----------
    path : Path
        Evidence file to open in binary mode.

    Returns
    -------
    bytes
        Raw native evidence bytes.

    Raises
    ------
    OSError
        If the evidence file cannot be read.
    ValueError
        If it is empty or exceeds the evidence byte budget.
    """
    with path.open("rb") as stream:
        content = stream.read(LIMIT + 1)
    if not content or len(content) > LIMIT:
        raise ValueError(f"Empty or oversized evidence file {path.name}")
    return content


def evidence_stream(root: Path, spec: dict[str, str], streams: dict[str, str] | None = None) -> bytes:
    """Read and verify an individual native or archived report.

    Parameters
    ----------
    root : Path
        Resolved local directory for evidence files.
    spec : dict[str, str]
        Local filename and its expected SHA-256 digest.
    streams : dict[str, str] or None
        Archived UTF-8 streams by filename. None reads local files from root.

    Returns
    -------
    bytes
        Report bytes matching the recorded digest.

    Raises
    ------
    ValueError
        If a filename, stream, file location, or digest is invalid.
    OSError
        If required local evidence cannot be read.
    """
    name, expected = spec["file"], spec["sha256"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name) or DIGEST.fullmatch(expected) is None:
        raise ValueError("Evidence requires a local filename and a SHA-256 digest")
    if streams is None:
        path = root / name
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError(f"Evidence file is missing, linked or outside its directory {name}")
        content = read_evidence(path)
    else:
        value = streams.get(name)
        if not isinstance(value, str) or not value:
            raise ValueError(f"Missing or empty archived evidence stream {name}")
        content = value.encode("utf-8")
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"Evidence bytes changed for {name}")
    return content


def publisher_metrics(content: bytes) -> dict[str, float]:
    """Parse one complete native metric set at the publisher's original scale.

    Parameters
    ----------
    content : bytes
        UTF-8 publisher stdout containing the correctness and coverage metrics.

    Returns
    -------
    dict[str, float]
        Syntax, executable, line, and branch measurements as finite fractions.

    Raises
    ------
    ValueError
        If metrics are missing, repeated, or outside the original fraction scale.
    """
    text = content.decode("utf-8").replace("\r\n", "\n")
    syntax = re.findall(r"^Syntax Correctness: ([^\n]+)$", text, re.MULTILINE)
    executable = re.findall(r"^Executable Correctness: ([^\n]+)$", text, re.MULTILINE)
    coverage = COVERAGE.findall(text)
    if len(syntax) != 1 or len(executable) != 1 or len(coverage) != 1:
        raise ValueError("Native output requires one complete TestEval metric set")
    metrics = tuple(float(item) for item in (syntax[0], executable[0], *coverage[0]))
    if any(not math.isfinite(value) or not 0 <= value <= 1 for value in metrics):
        raise ValueError("Native TestEval metrics must be finite fractions")
    labels = ("syntax_correctness", "executable_correctness", "line_coverage", "branch_coverage")
    return dict(zip(labels, metrics, strict=True))


def _case_outcome(case: ElementTree.Element, identifier: str) -> ElementTree.Element | None:
    outcomes = [child for child in case if child.tag not in CASE_METADATA]
    if any(child.tag not in OUTCOMES for child in outcomes):
        raise ValueError(f"Unsupported independent outcome for {identifier}")
    if len(outcomes) > 1:
        raise ValueError(f"Conflicting independent outcomes for {identifier}")
    return outcomes[0] if outcomes else None


def _strict_xpass(failure: ElementTree.Element) -> bool:
    # Pytest emits a synthetic JUnit failure when a strict expected failure passes.
    return any(
        text.strip().partition(" ")[0] == "[XPASS(strict)]" for text in (failure.get("message", ""), failure.text or "")
    )


def _call_status(case: ElementTree.Element, outcome: ElementTree.Element | None, required: bool) -> str | None:
    """Reconcile the call phase with JUnit. Setup errors and skips may have no call."""
    calls = case.findall("./properties/property[@name='testeval.call']")
    legacy = case.findall("./properties/property[@name='testeval.non_strict_xpass']")
    if legacy:
        if required or calls or len(legacy) != 1 or legacy[0].get("value") != "1" or outcome is not None:
            raise ValueError("Inconsistent unexpected pass marker")
        return "xpass"
    tag = outcome.tag if outcome is not None else "pass"
    if not calls and (not required or tag in {"skipped", "error"}):
        return None
    allowed = {
        "pass": {"passed", "xpass"},
        "failure": {"failed"},
        "skipped": {"skipped"},
        "error": {"passed", "failed", "skipped", "xpass"},
    }
    if len(calls) != 1 or calls[0].get("value") not in allowed[tag]:
        raise ValueError("Missing or inconsistent pytest call outcome")
    return calls[0].attrib["value"]


class PytestCase(NamedTuple):
    """Keep the original JUnit identity and the two independent outcome signals."""

    identity: tuple[str, str]
    outcome: str
    call: str | None


def pytest_case_report(
    content: bytes, status_text: bytes, *, require_plugin: bool = False
) -> tuple[dict[str, int], tuple[PytestCase, ...]]:
    """Reconcile native case outcomes, suite counts, and process exit.

    Parameters
    ----------
    content : bytes
        UTF-8 independent pytest JUnit evidence.
    status_text : bytes
        ASCII text recording the process exit status.
    require_plugin : bool
        Require call evidence on every passing or failing case.

    Returns
    -------
    tuple of dict and tuple
        Counts and exit status followed by unique case records in JUnit order.
        Strict unexpected passes are included in native failures. Non-strict
        unexpected passes, when annotated by the collector, are included in passes.

    Raises
    ------
    ValueError
        If the case inventory, suite counts, or exit status disagree.
    ElementTree.ParseError
        If the JUnit report contains invalid XML.
    DefusedXmlException
        If the XML includes a forbidden declaration.
    """
    text = content.decode("utf-8")
    document = SafeXML.fromstring(text, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    if document.tag not in {"testsuite", "testsuites"}:
        raise ValueError("Independent pytest evidence must be JUnit XML")
    suites = [document] if document.tag == "testsuite" else document.findall("testsuite")
    counts = dict(tests=0, failures=0, errors=0, skipped=0)
    seen: dict[str, PytestCase] = {}
    strict_xpasses = non_strict_xpasses = 0
    for suite in suites:
        measured = dict.fromkeys(counts, 0)
        for case in suite.findall("testcase"):
            module, name = case.attrib["classname"], case.attrib["name"]
            if not module.strip() or not name.strip():
                raise ValueError("Independent pytest case requires a module and name")
            identifier = f"{module}::{name}"
            if identifier in seen:
                raise ValueError(f"Duplicate independent test case {identifier}")
            outcome = _case_outcome(case, identifier)
            call = _call_status(case, outcome, require_plugin)
            result = "passed" if outcome is None else outcome.tag
            if outcome is None and call == "xpass":
                non_strict_xpasses += 1
                result = "xpass"
            if outcome is not None:
                measured[OUTCOMES[outcome.tag]] += 1
                if outcome.tag == "failure" and _strict_xpass(outcome):
                    strict_xpasses += 1
                    result = "strict_xpass"
                elif outcome.tag == "skipped" and outcome.get("type") == "pytest.xfail":
                    result = "xfail"
            seen[identifier] = PytestCase((module, name), result, call)
            measured["tests"] += 1
        if any(int(suite.attrib[key]) != value for key, value in measured.items()):
            raise ValueError("JUnit totals disagree with the individual test cases")
        for key, count in measured.items():
            counts[key] += count
    if not seen or len(document.findall(".//testcase")) != counts["tests"]:
        raise ValueError("Independent pytest collected a different case set")
    if any(sum(1 for _ in document.iter(tag)) != counts[key] for tag, key in OUTCOMES.items()):
        raise ValueError("JUnit contains misplaced case outcomes")
    if any(int(document.attrib[key]) != counts[key] for key in counts.keys() & document.attrib.keys()):
        raise ValueError("JUnit aggregate totals disagree with the individual suites")
    status = int(status_text.decode("ascii").strip())
    if status != int(bool(counts["failures"] + counts["errors"])):
        raise ValueError("Independent pytest exit disagrees with the recorded outcomes")
    passed = counts["tests"] - counts["failures"] - counts["errors"] - counts["skipped"]
    if non_strict_xpasses:
        counts["non_strict_xpasses"] = non_strict_xpasses
    if strict_xpasses:
        counts["strict_xpasses"] = strict_xpasses
    return {**counts, "passed": passed, "exit": status}, tuple(seen.values())


def ordered_pytest_report(
    content: bytes, status_text: bytes, *, require_plugin: bool = False
) -> tuple[dict[str, int], tuple[str, ...]]:
    """Project the verified case records onto the grader's original inventory format."""
    counts, cases = pytest_case_report(content, status_text, require_plugin=require_plugin)
    return counts, tuple("::".join(case.identity) for case in cases)


def pytest_report(content: bytes, status_text: bytes) -> tuple[dict[str, int], set[str]]:
    """Return the unordered case inventory used by independent calibration plans."""
    counts, order = ordered_pytest_report(content, status_text)
    return counts, set(order)


def independent_pytest(content: bytes, status_text: bytes, expected: list[str]) -> dict[str, int]:
    """Verify an authored case inventory against the native report.

    Parameters
    ----------
    content : bytes
        UTF-8 native pytest JUnit evidence.
    status_text : bytes
        ASCII process exit evidence.
    expected : list[str]
        Nonempty, unique case identifiers in ``module::name`` form.

    Returns
    -------
    dict[str, int]
        Verified outcome counts and exit status.

    Raises
    ------
    ValueError
        If the expected case inventory is invalid or differs from the native report.
    """
    if not expected or len(expected) != len(set(expected)):
        raise ValueError("The contract requires distinct expected independent tests")
    counts, seen = pytest_report(content, status_text)
    if counts.get("strict_xpasses") or counts.get("non_strict_xpasses"):
        raise ValueError("An unexpected pass cannot establish calibration outcomes")
    if seen != set(expected):
        raise ValueError("Independent pytest collected a different case set")
    return counts


def inspect(directory: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    """Recompute the documented calibration from the complete pinned receipts.

    Parameters
    ----------
    directory : Path
        Calibration directory containing the local evidence directory.
    manifest : dict[str, Any]
        Versioned manifest with exact evidence filenames, digests, and case IDs.

    Returns
    -------
    dict[str, Any]
        Versioned case metrics and independent outcomes for the model-free calibration.

    Raises
    ------
    ValueError
        If the evidence directory, declared streams, or recorded outcomes disagree.
    """
    root = (directory / "evidence").resolve(strict=True)
    if root.parent != directory.resolve(strict=True):
        raise ValueError("Evidence directory is outside the calibration")
    version = manifest["schema_version"]
    cases = manifest["cases"]
    if type(version) is not int or version not in {1, 2} or not isinstance(cases, dict) or not cases:
        raise ValueError("A versioned TestEval calibration manifest is required")
    streams = None
    if version == 2:
        streams = strict_json(evidence_stream(root, manifest["stream_archive"]).decode("utf-8"))
        required = {manifest["terminal"]["file"]}
        for spec in cases.values():
            required.update(spec[key]["file"] for key in ("publisher_stdout", "independent_junit", "independent_exit"))
        if not isinstance(streams, dict) or streams.keys() != required:
            raise ValueError("The archive must contain exactly the declared evidence streams")
    [terminal_count, terminal_exit] = evidence_stream(root, manifest["terminal"], streams).decode("ascii").splitlines()
    if (terminal_count, terminal_exit) != ("temporary_storage_removed=true", "exit=0"):
        raise ValueError("The model-free calibration did not complete cleanly")
    return {
        "schema_version": 1,
        "cases": {
            name: {
                "native_metrics": publisher_metrics(evidence_stream(root, spec["publisher_stdout"], streams)),
                "independent_pytest": independent_pytest(
                    evidence_stream(root, spec["independent_junit"], streams),
                    evidence_stream(root, spec["independent_exit"], streams),
                    spec["expected_independent_tests"],
                ),
            }
            for name, spec in cases.items()
        },
        "composite_score": None,
        "model_attempts": 0,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build arguments for inspecting or checking the TestEval calibration.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the calibration directory, check mode, and output format.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--directory", type=Path, default=DEFAULT, help="Calibration directory containing manifest.json"
    )
    parser.add_argument("--check", action="store_true", help="Verify the published result without writing")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable validation output")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Validate the recorded calibration and print its inspection or check result.

    Parameters
    ----------
    argv : list[str] or None
        Arguments excluding the script name. None uses the process arguments.

    Returns
    -------
    int
        Zero when the calibration validates or one when the evidence fails.
    """
    args = build_parser().parse_args(argv)
    try:
        result = inspect(args.directory, strict_json(read_evidence(args.directory / "manifest.json").decode("utf-8")))
        if args.check:
            expected = strict_json(read_evidence(args.directory / "result.json").decode("utf-8"))
            if expected != result:
                raise ValueError("Published TestEval calibration differs from the recorded evidence")
    except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError, DefusedXmlException) as error:
        if args.json:
            print(json.dumps({"ok": False, "error": str(error)}))
        else:
            print(str(error), file=sys.stderr)
        return 1
    if args.json or not args.check:
        print(json.dumps({"ok": True, "result": result}, indent=2))
    else:
        print(f"Verified {len(result['cases'])} TestEval calibration cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
