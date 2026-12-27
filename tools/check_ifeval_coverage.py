"""Verify Google's IFEval tests and exercise the strict scorer on every published input, without a model."""

from __future__ import annotations

import argparse
import json
import random
import unittest
from collections import Counter
from importlib import import_module
from pathlib import Path
from typing import Any

import muse_ifeval as study
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json

RESULT = study.ROOT / "artifacts/external-benchmark-integrations/ifeval-strict-v1/result.json"
TESTS = {
    "instructions_test.py": "e677c190c393162f7733e89ca3b47ae98b6d9e816d800681d6e14ad918128de5",
    "instructions_util_test.py": "e8e17d434e074c6e2ad997334f4d743b3cafe0abf15cca46d4cf97b94d67ccfe",
}
LANGUAGE = "language:response_language"


def original_tests(assets: Path, scorer: Any) -> int:
    """Run the pinned suites alongside the same scorer. No silent skips or discovery failures."""
    root = Path(scorer.__file__).parent
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for file, digest in TESTS.items():
        (root / file).write_bytes(study.pinned(assets / file, digest))
        module = import_module(f"{scorer.__package__}.{Path(file).stem}")
        suite.addTests(loader.loadTestsFromModule(module))
    result = unittest.TestResult()
    suite.run(result)
    if not result.wasSuccessful() or result.skipped or result.expectedFailures or result.testsRun != 48:
        raise ValueError("Incomplete publisher tests")
    return result.testsRun


def exercise(scorer: Any, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Keep whole-prompt acceptance separate from individual requirements on the same input."""
    totals: Counter[str] = Counter()
    accepted: Counter[str] = Counter()
    ordered = []
    prompts = languages_only = 0
    languages = set()
    for row in rows:
        kinds = row["instruction_id_list"]
        if not kinds or any(study.strict(scorer, row, "")):
            raise ValueError("Invalid blank control")
        # A fixed non-language string exercises the verifier, including its exception behavior.
        bits = study.strict(scorer, row, "12345")
        ordered.append(bits)
        prompts += all(bits)
        languages_only += all(bits) and kinds == [LANGUAGE]
        for kind, args, passed in zip(kinds, row["kwargs"], bits, strict=True):
            totals[kind] += 1
            accepted[kind] += passed
            if kind == LANGUAGE:
                languages.add(args["language"])
    return {
        "prompts": len(rows),
        "instructions": totals.total(),
        "instruction_types": len(totals),
        "requested_languages": len(languages),
        "blank_requirements_accepted": 0,
        "numeric_prompts_accepted": prompts,
        "numeric_instruction_grades_sha256": study.sha256(study.encode(ordered)),
        "numeric_language_only_prompts_accepted": languages_only,
        "by_type": {k: {"total": totals[k], "numeric_accepted": accepted[k]} for k in sorted(totals)},
    }


def observe(assets: Path, tokenizers: Path) -> dict[str, Any]:
    raw = study.pinned(assets / "input_data.jsonl", study.FRAME)
    rows = [strict_json(line) for line in raw.splitlines()]
    if len({r["key"] for r in rows}) != len(rows) or len({r["prompt"] for r in rows}) != len(rows):
        raise ValueError("Ambiguous input")
    with study.publisher(assets, tokenizers) as scorer:
        detector = import_module("langdetect")
        old_seed = detector.DetectorFactory.seed
        state = random.getstate()
        try:
            detector.DetectorFactory.seed = 0
            random.seed(0)
            tests = original_tests(assets, scorer)
            study.qualify(scorer)
            try:
                detector.detect("12345")
            except detector.LangDetectException:
                pass
            else:
                raise ValueError("Control no longer triggers a detection error")
            coverage = exercise(scorer, rows)
        finally:
            detector.DetectorFactory.seed = old_seed
            random.setstate(state)
    return {
        "schema_version": 1,
        "source_revision": study.SOURCE,
        "input_sha256": study.FRAME,
        "packages": study.PACKAGES,
        "seed": 0,
        "publisher_tests_passed": tests,
        "model_invocations": 0,
        **coverage,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--tokenizers", required=True, type=Path)
    parser.add_argument("--check", action="store_true", help="Require agreement with the reviewed result")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = observe(args.assets, args.tokenizers)
        if args.check and study.encode(result) != study.encode(strict_json(RESULT.read_bytes())):
            raise ValueError("Unexpected coverage")
    except (*REPORT_ERRORS, RuntimeError, AttributeError, AssertionError):
        print('{"ok": false}' if args.json else "IFEval validation failed.")
        return 1
    print(json.dumps({"ok": True, **result}, indent=2) if args.json else "IFEval scorer controls passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
