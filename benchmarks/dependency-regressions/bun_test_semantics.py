"""Replay a Bun test selection and expected-failure experiment in disposable projects."""

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

SOURCE = """import { test, expect } from "bun:test";
import { appendFileSync } from "node:fs";
const mark = s => appendFileSync("markers.txt", s+"\\n");
SIBLING("unrelated", () => { mark('sibling'); expect(10).toBeGreaterThan(0); });
TARGET("round up", () => {
  mark("required-entered");
  expect(ACTUAL).toBe(Math.ceil(7/3));
  mark("assertion-returned");
});
"""
# Compare a passing implementation and a plausible rounding error under
# ordinary and inverted expectations. Other cases leave the defect in place.
CASES = {
    "passing": ("test", 3, []),
    "regression": ("test", 2, []),
    "expected-failure": ("test.failing", 2, []),
    "unexpected-pass": ("test.failing", 3, []),
    "skip": ("test.skip", 2, []),
    "todo": ("test.todo", 2, []),
    "only": ("test", 2, []),
    "only-flag": ("test", 2, ["--only"]),
    "filter-sibling": ("test", 2, ["-t", "unrelated"]),
    "filter-none": ("test", 2, ["-t", "absent"]),
    "duplicate-title": ("test.skip", 2, []),
}


def sample(name: str) -> bytes:
    target, actual, _ = CASES[name]
    sibling = "test.only" if name in {"only", "only-flag"} else "test"
    source = SOURCE.replace("SIBLING", sibling).replace("TARGET", target).replace("ACTUAL", str(actual))
    if name == "duplicate-title":
        source = source.replace("unrelated", "round up")
    return source.encode()


def observe(executable: Path, name: str) -> dict:
    source = sample(name)
    args = ["test", "./sample.test.js", "--reporter=junit", "--reporter-outfile=./report.xml", *CASES[name][2]]
    with TemporaryDirectory() as work:
        root = Path(work)
        (root / "sample.test.js").write_bytes(source)
        environment = dict(os.environ, CI="1", DO_NOT_TRACK="1", BUN_RUNTIME_TRANSPILER_CACHE_PATH="0")
        run = subprocess.run(
            [executable, *args], cwd=root, env=environment, timeout=12, capture_output=True, check=False
        )
        markers = root / "markers.txt"
        report = root / "report.xml"
        cases = []
        if report.is_file():
            for case in ElementTree.parse(report).iter("testcase"):
                cases.append(
                    {
                        "title": case.get("name"),
                        "line": case.get("line"),
                        "assertions": case.get("assertions"),
                        "children": [element.tag for element in case],
                    }
                )
        return {
            "name": name,
            "source_sha256": hashlib.sha256(source).hexdigest(),
            "arguments": args,
            "exit": run.returncode,
            "markers": markers.read_text(encoding="utf-8").splitlines() if markers.exists() else [],
            "ci_rejected_only": b".only is disabled in CI" in run.stderr,
            "report": cases if report.is_file() else None,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("--check", type=Path, help="Require agreement with a forward-order observation file")
    parser.add_argument("--reverse", action="store_true")
    args = parser.parse_args()
    executable = args.executable.resolve(strict=True)
    names = list(CASES)
    if args.reverse:
        names.reverse()
    observations = [observe(executable, name) for name in names]
    print(json.dumps(observations, indent=2))
    if args.check is None:
        return 0
    expected = json.loads(args.check.read_bytes())
    if args.reverse:
        observations.reverse()
    if not isinstance(expected, list):
        parser.error("Expected a JSON array of records")
    return int(json.dumps(observations, sort_keys=True) != json.dumps(expected, sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())
