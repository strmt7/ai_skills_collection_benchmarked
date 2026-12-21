#!/usr/bin/env python3
"""Verify the pytest and CTRF 0.3.6 report profile used by a SkillsBench verifier."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Any

from _trial_transcript import strict_json

PROFILE = "skillsbench-pytest-ctrf-0.3.6"
MAX_REPORT_BYTES = 512 * 1024
MAX_NODE_ID_CHARS = 4096
PROGRESS = re.compile(
    r"^\.\./verifier/(\S[^:]*::.+?) (PASSED|FAILED|ERROR|SKIPPED)(?: \((.*)\))?[ \t]+\[[ \t]*([0-9]+)%\]$"
)
SHORT = re.compile(r"^(PASSED|FAILED|ERROR) \.\./verifier/(.+)$")
SKIP_SHORT = re.compile(r"^SKIPPED \[([1-9]\d*)\] (?:\.\.)?/verifier/([A-Za-z0-9_./-]+\.py):[1-9]\d*: .+$")
TERMINAL = re.compile(r"=+ (.+?) in \d+(?:\.\d+)?s(?: \([0-9:]+\))? =+")
NODE = re.compile(r"[A-Za-z0-9_./-]+\.py::[A-Za-z0-9_:]+(?:\[.*\])?")


def _text(raw: bytes) -> str:
    if not 0 < len(raw) <= MAX_REPORT_BYTES:
        raise ValueError("Native report is empty or exceeds its size bound")
    return raw.decode("utf-8", errors="strict")


def _pytest_cases(raw: bytes, pytest_version: str) -> dict[str, str]:
    lines = _text(raw).splitlines()
    collected = None
    root = [line for line in lines if line.startswith("rootdir: ")]
    platforms = [line for line in lines if line.startswith("platform ")]
    plugins = [line for line in lines if line.startswith("plugins: ")]
    if (
        root != ["rootdir: /verifier"]
        or len(platforms) != 1
        or re.search(rf"\bpytest-{re.escape(pytest_version)}(?:,|\s|$)", platforms[0]) is None
        or len(plugins) != 1
        or "json-ctrf-0.3.6" not in plugins[0].removeprefix("plugins: ").split(", ")
    ):
        raise ValueError("Pytest output differs from the declared verifier profile")

    progress: dict[str, str] = {}
    percentages = []
    for line in lines:
        if line.startswith("collecting ... collected"):
            collection = re.fullmatch(r"collecting \.\.\. collected (\d+) items?", line)
            if collection is None or collected is not None:
                raise ValueError("Pytest output has a malformed or repeated collection report")
            collected = collection[1]
            continue
        match = PROGRESS.fullmatch(line)
        if match is None:
            if re.match(r"\.\./verifier/[^:]+\.py::", line):
                raise ValueError("Pytest output has a malformed progress row")
            continue
        if collected is None:
            raise ValueError("Pytest output has progress before collection")
        node, status, reason, percent = match.groups()
        if (
            (reason is not None and status != "SKIPPED")
            or len(node) > MAX_NODE_ID_CHARS
            or NODE.fullmatch(node) is None
            or ".." in node.split("::", 1)[0].split("/")
            or node in progress
        ):
            raise ValueError("Pytest output has an invalid or duplicate case ID")
        progress[node] = status.lower()
        percentages.append(percent)
    if not progress or collected != str(len(progress)):
        raise ValueError("Pytest case inventory is incomplete")
    if any(value != str(index * 100 // len(progress)) for index, value in enumerate(percentages, 1)):
        raise ValueError("Pytest progress percentage disagrees with case order")

    summaries = [index for index, line in enumerate(lines) if re.fullmatch(r"=+ short test summary info =+", line)]
    terminal = TERMINAL.fullmatch(lines[-1]) if lines else None
    if len(summaries) != 1 or terminal is None or any(TERMINAL.fullmatch(line) for line in lines[:-1]):
        raise ValueError("Pytest output has no complete terminal summary")
    summary = {}
    skipped: Counter[str] = Counter()
    for line in lines[summaries[0] + 1 : -1]:
        if match := SKIP_SHORT.fullmatch(line):
            count, source_file = match.groups()
            skipped[source_file] += int(count)
            continue
        match = SHORT.fullmatch(line)
        if match is None:
            if line.startswith(("PASSED ", "FAILED ", "ERROR ", "SKIPPED ")):
                raise ValueError("Pytest short summary has a malformed outcome")
            continue
        status, detail = match.groups()
        # A failure may append its diagnostic after " - ". The parameter ID
        # itself can contain that sequence, so use the recorded node IDs.
        selected = detail if detail in progress else None
        for separator in re.finditer(" - ", detail):
            if separator.start() > MAX_NODE_ID_CHARS:
                break
            candidate = detail[: separator.start()]
            if candidate in progress:
                if selected is not None:
                    raise ValueError("Pytest short summary has an ambiguous case ID")
                selected = candidate
        if selected is None or selected in summary:
            raise ValueError("Pytest short summary has an invalid or ambiguous case ID")
        summary[selected] = status.lower()
    if summary != {node: status for node, status in progress.items() if status != "skipped"}:
        raise ValueError("Pytest progress and short summary disagree")
    if skipped != Counter(node.split("::", 1)[0] for node, status in progress.items() if status == "skipped"):
        raise ValueError("Pytest progress and grouped skips disagree")

    counts = {}
    for entry in terminal[1].split(", "):
        count = re.fullmatch(r"(\d+) (passed|failed|skipped|errors?|warnings?)", entry)
        if count is None:
            raise ValueError("Pytest terminal summary contains an unsupported outcome")
        label = count[2].removesuffix("s")
        if label in counts:
            raise ValueError("Pytest terminal summary repeats an outcome")
        counts[label] = int(count[1])
    observed = Counter(progress.values())
    if any(counts.get(status, 0) != observed[status] for status in ("passed", "failed", "skipped", "error")):
        raise ValueError("Pytest terminal counts disagree with its case outcomes")
    return progress


def _ctrf_cases(raw: bytes, pytest_version: str) -> dict[str, str]:
    report = strict_json(_text(raw))
    results = report.get("results") if isinstance(report, dict) else None
    if not isinstance(results, dict):
        raise ValueError("CTRF results are missing")
    tool = results.get("tool")
    summary, rows = results.get("summary"), results.get("tests")
    if not isinstance(tool, dict) or (tool.get("name"), tool.get("version")) != ("pytest", pytest_version):
        raise ValueError("CTRF tool differs from the declared pytest version")
    if not isinstance(rows, list) or not rows or not isinstance(summary, dict):
        raise ValueError("CTRF case outcomes are missing")
    outcomes: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("CTRF case must be an object")
        name, status = row.get("name"), row.get("status")
        if not isinstance(name, str) or not name or name in outcomes or status not in ("passed", "failed", "skipped"):
            raise ValueError("CTRF has a duplicate or unsupported case outcome")
        outcomes[name] = status
    observed = Counter(outcomes.values())
    counts = {
        "tests": len(outcomes),
        "passed": observed["passed"],
        "failed": observed["failed"],
        "skipped": observed["skipped"],
        "pending": 0,
        "other": 0,
    }
    if any(type(summary.get(key)) is not int or summary[key] != count for key, count in counts.items()):
        raise ValueError("CTRF summary disagrees with its case outcomes")
    return outcomes


def _grouped_outcomes(cases: dict[str, str]) -> dict[str, str]:
    """Reproduce pytest-json-ctrf 0.3.6 Report.process_retries and TestObject.status."""
    grouped: dict[str, str] = {}
    for node, status in cases.items():
        name = node.partition("[")[0]
        # A skip or failure locks the group, even when a later parameter passes.
        if grouped.get(name, "passed") == "passed":
            grouped[name] = "failed" if status == "error" else status
    return grouped


def verify_reports(
    *,
    ctrf: bytes,
    pytest_output: bytes,
    reward: bytes,
    expected_node_ids_sha256: str,
    pytest_version: str,
) -> dict[str, Any]:
    """Reconcile the pinned reporter's grouped reward with native pytest output.

    Parameters
    ----------
    ctrf : bytes
        CTRF 0.3.6 JSON report containing final outcomes by test function.
    pytest_output : bytes
        Native pytest console output with cases in execution order.
    reward : bytes
        Recorded grouped reward as a short UTF-8 decimal.
    expected_node_ids_sha256 : str
        Independently frozen SHA-256 of the newline-separated ordered pytest node IDs.
    pytest_version : str
        Exact pytest version expected in both reports.

    Returns
    -------
    dict
        Reporter profile, grouped reward, totals by reporter and SHA-256
        digests for the node inventory and supplied reports.

    Raises
    ------
    ValueError
        If report values, versions, grouped results or the frozen inventory disagree.
    """
    if re.fullmatch(r"[0-9a-f]{64}", expected_node_ids_sha256) is None:
        raise ValueError("An independently frozen, ordered case inventory digest is required")
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", pytest_version) is None:
        raise ValueError("An exact pytest version is required")
    pytest_cases = _pytest_cases(pytest_output, pytest_version)
    inventory = hashlib.sha256("\n".join(pytest_cases).encode("utf-8")).hexdigest()
    if inventory != expected_node_ids_sha256:
        raise ValueError("Pytest case inventory differs from the frozen digest")
    ctrf_cases = _ctrf_cases(ctrf, pytest_version)
    if _grouped_outcomes(pytest_cases) != ctrf_cases:
        raise ValueError("CTRF does not match the pinned reporter's grouped outcomes")

    value = _text(reward).strip()
    if re.fullmatch(r"(?:0|1)(?:\.\d{1,3})?", value) is None:
        raise ValueError("Native reward is missing or malformed")
    pytest_counts, ctrf_counts = Counter(pytest_cases.values()), Counter(ctrf_cases.values())
    if Decimal(value) != Decimal(str(round(ctrf_counts["passed"] / len(ctrf_cases), 3))):
        raise ValueError("Native reward disagrees with the grouped result")
    ctrf_totals = {"tests": len(ctrf_cases), "passed": ctrf_counts["passed"], "failed": ctrf_counts["failed"]}
    pytest_totals = {"tests": len(pytest_cases), "passed": pytest_counts["passed"], "failed": pytest_counts["failed"]}
    if ctrf_counts["skipped"]:
        ctrf_totals["skipped"] = ctrf_counts["skipped"]
    if pytest_counts["skipped"]:
        pytest_totals["skipped"] = pytest_counts["skipped"]
    if pytest_counts["error"]:
        pytest_totals["errors"] = pytest_counts["error"]
    return {
        "profile": PROFILE,
        "official_grouped_reward": float(value),
        "ctrf": ctrf_totals,
        "pytest": pytest_totals,
        "ordered_node_ids_sha256": inventory,
        "report_sha256": {
            key: hashlib.sha256(raw).hexdigest()
            for key, raw in (("ctrf", ctrf), ("pytest_output", pytest_output), ("reward", reward))
        },
    }


def _read_report(path: Path) -> bytes:
    with path.open("rb") as stream:
        return stream.read(MAX_REPORT_BYTES + 1)


def build_parser() -> argparse.ArgumentParser:
    """Build the SkillsBench report verification command parser.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the two report files, reward, ordered node digest and pytest version.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ctrf", type=Path, required=True)
    parser.add_argument("--pytest-output", type=Path, required=True)
    parser.add_argument("--reward", type=Path, required=True)
    parser.add_argument("--expected-node-ids-sha256", required=True)
    parser.add_argument("--pytest-version", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Verify SkillsBench reporter evidence and print its JSON result.

    Parameters
    ----------
    argv : list of str or None, optional
        Arguments excluding the executable name. ``None`` uses the process arguments.

    Returns
    -------
    int
        Zero for verified reports or two for an unscored result caused by an
        input or validation error.
    """
    args = build_parser().parse_args(argv)
    try:
        result = verify_reports(
            ctrf=_read_report(args.ctrf),
            pytest_output=_read_report(args.pytest_output),
            reward=_read_report(args.reward),
            expected_node_ids_sha256=args.expected_node_ids_sha256,
            pytest_version=args.pytest_version,
        )
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "unscored", "error": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps({"status": "verified_reports", **result}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
