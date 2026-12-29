# /// script
# requires-python = ">=3.11"
# dependencies = ["defusedxml==0.7.1"]
# ///
"""Compare the case identities and reported outcomes of two single-suite pytest JUnit reports."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from xml.etree.ElementTree import ParseError

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

Identity = tuple[str, str]
Cases = dict[Identity, str]
MAX_BYTES = 16 * 1024**2
PASS = "reported_pass"
SKIPS = {"pytest.skip", "pytest.xfail"}
STRICT_XPASS = "pytest.strict_xpass"
UNSUCCESSFUL = {"error", "failure", STRICT_XPASS}


def inventory(path: Path) -> Cases:
    """Reject ambiguous identities, partial reports and unsupported result formats."""
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Report exceeds 16 MiB")
    root = ElementTree.fromstring(raw, forbid_dtd=True)
    if root.tag != "testsuites" or len(root) != 1 or root[0].tag != "testsuite":
        raise ValueError("Expected one pytest suite")
    suite = root[0]
    cases: Cases = {}
    counts: Counter[str] = Counter()
    for case in suite:
        if case.tag == "properties":
            continue
        key = (case.get("classname", ""), case.get("name", ""))
        if case.tag != "testcase" or not all(key) or key in cases or "status" in case.attrib:
            raise ValueError("Ambiguous test identity or unexpected case format")
        events = [node for node in case if node.tag not in {"properties", "system-out", "system-err"}]
        if len(events) > 1:
            raise ValueError("Multiple outcomes for one case")
        outcome = PASS
        if events:
            event = events[0]
            counts[event.tag] += 1
            if event.tag == "failure" and event.get("message", "").startswith("[XPASS(strict)]"):
                # Pytest reports an unexpected success as a suite failure in strict mode.
                outcome = STRICT_XPASS
            elif event.tag in {"failure", "error"}:
                outcome = event.tag
            elif event.tag == "skipped" and event.get("type") in SKIPS:
                outcome = event.attrib["type"]
            else:
                raise ValueError("Unexpected test outcome")
        cases[key] = outcome
    totals = {
        "tests": len(cases),
        "errors": counts["error"],
        "failures": counts["failure"],
        "skipped": counts["skipped"],
    }
    if not cases or any(suite.get(name) != str(number) for name, number in totals.items()):
        raise ValueError("Empty suite or inconsistent totals")
    return cases


def compare(
    before: Cases,
    after: Cases,
    limit: int,
    exit_codes: tuple[int, int] | None = None,
    required: tuple[Identity, ...] = (),
    required_passes: tuple[Identity, ...] = (),
) -> dict[str, object]:
    """Surface reductions in scope separately from failures in the second run."""
    targets = required + required_passes
    if targets and (
        exit_codes is None
        or len(set(targets)) != len(targets)
        or any(not part.strip() for key in targets for part in key)
    ):
        raise ValueError("Named checks need distinct case identities and both process exits")
    issues: Counter[str] = Counter()
    examples: list[dict[str, object]] = []
    for key in sorted(before.keys() | after.keys()):
        previous, current = before.get(key), after.get(key)
        if current is None:
            reason = "missing"
        elif current in UNSUCCESSFUL:
            reason = current
        elif current in SKIPS and previous != current:
            reason = "new_or_changed_skip"
        else:
            continue
        issues[reason] += 1
        if len(examples) < limit:
            label = [part if len(part) <= 160 else part[:159] + "…" for part in key]
            examples.append({"case": label, "before": previous, "after": current})
    if PASS not in after.values():
        issues["no_reported_pass"] = 1
    if exit_codes is not None:
        # A red baseline can be expected. An interrupted or contradictory one needs review.
        has_failures = any(outcome in UNSUCCESSFUL for outcome in before.values())
        if exit_codes[0] != int(has_failures):
            issues["baseline_exit_mismatch"] = 1
        if exit_codes[1] != 0:
            issues["unsuccessful_after_run"] = 1
        elif any(issues[reason] for reason in UNSUCCESSFUL):
            issues["after_exit_mismatch"] = 1
    recovered = 0
    for key in required:
        failed = before.get(key) == "failure"
        passed = after.get(key) == PASS
        if not failed:
            issues["target_not_failing_before"] += 1
        if not passed:
            issues["target_not_passing_after"] += 1
        if failed and passed:
            recovered += 1
    # Either run may have applied the same incorrect selection filter.
    confirmed = 0
    for key in required_passes:
        if key not in after:
            issues["required_case_missing"] += 1
        elif after[key] != PASS:
            issues["required_case_not_passing"] += 1
        else:
            confirmed += 1
    result: dict[str, object] = {
        "status": "review" if issues else "retained",
        "exit_codes": exit_codes,
        "before": Counter(before.values()),
        "after": Counter(after.values()),
        "added": len(after.keys() - before.keys()),
        "issues": issues,
        "examples": examples,
    }
    if required:
        result["required_fixes"] = {"requested": len(required), "failure_to_pass": recovered}
    if required_passes:
        result["required_passes"] = {"requested": len(required_passes), "reported_pass": confirmed}
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument(
        "--exit-codes",
        nargs=2,
        type=int,
        metavar=("BEFORE", "AFTER"),
        help="Also check both pytest process exits. Omit for report-only comparison.",
    )
    parser.add_argument(
        "--require-fix",
        nargs=2,
        action="append",
        default=[],
        metavar=("CLASSNAME", "NAME"),
        help="Require a reported failure then a pass for this exact JUnit case. Repeat for more. Needs --exit-codes.",
    )
    parser.add_argument(
        "--require-pass",
        nargs=2,
        action="append",
        default=[],
        metavar=("CLASSNAME", "NAME"),
        help="Require a reported pass in the final run, even for a new case. Repeat for more. Needs --exit-codes.",
    )
    parser.add_argument(
        "--show-cases", type=int, default=0, help="Include up to 100 local case IDs. May reveal test data."
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not 0 <= args.show_cases <= 100:
        print(json.dumps({"status": "invalid", "error": "Choose a case limit from 0 to 100"}))
        return 2
    try:
        codes = (args.exit_codes[0], args.exit_codes[1]) if args.exit_codes else None
        required = tuple((group, name) for group, name in args.require_fix)
        passes = tuple((group, name) for group, name in args.require_pass)
        result = compare(inventory(args.before), inventory(args.after), args.show_cases, codes, required, passes)
    except (OSError, ValueError, LookupError, DefusedXmlException, ParseError):
        print(
            json.dumps(
                {
                    "status": "invalid",
                    "error": "Check report paths, sizes, pytest XML, unique case identities and required exits",
                }
            )
        )
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(result["status"] != "retained")


if __name__ == "__main__":
    raise SystemExit(main())
