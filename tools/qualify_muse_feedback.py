"""Check ordinary project tests with a neutral edit or a single known defect. No hidden test patch or model."""

from __future__ import annotations

import argparse
import re
import tarfile
from pathlib import Path
from typing import Any

import muse_installed as study
import muse_repair as repair
import qualify_swebench_multilingual as publisher
from _muse_pair import encode, sha256
from _native_benchmark_runtime import write_json
from _swebench_controls import SOURCE_PATH, controls, export_sources
from _swebench_editor import BEGIN, DIVIDER, END, render, select, sources
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from report_muse_installed import PLANS

# Only the fixed, two-file control is accepted here. No user or model commands.
# The project runner and XML reader stay inside the disposable checkout.
SCRIPT = r"""set -euo pipefail
test -x ./vendor/bin/phpunit
test -f phpunit.xml.dist
test ! -e /tmp/ordinary.xml
./vendor/bin/phpunit --version | head -1
original() {
    local expected current
    expected=$(git rev-parse --verify "HEAD:$1")
    current=$(git hash-object --no-filters "$1")
    test "$expected" = "$current"
}
verify_edit() {
    if test -s /tmp/change.patch; then
        @checks@
    else
        for source in @sources@; do original "$source"; done
    fi
}
verify_edit
for target in @tests@; do
    tracked=$(git ls-tree --name-only HEAD -- "$target")
    if test -z "$tracked"; then
        echo '["missing"]'
        continue
    fi
    test "$tracked" = "$target"
    test -f "$target"
    test ! -L "$target"
    original "$target"
    code=0
    timeout -k 2 45 ./vendor/bin/phpunit --do-not-cache-result --colors=never --log-junit /tmp/ordinary.xml "$target" >/dev/null 2>&1 || code=$?
    original "$target"
    verify_edit
    if test "$code" -ge 124 || ! test -s /tmp/ordinary.xml; then
        printf '["incomplete",%d]\n' "$code"
    else
        TEST_EXIT="$code" php <<'PHP'
<?php
$doc = new DOMDocument();
if (!$doc->load('/tmp/ordinary.xml', LIBXML_NONET)) {exit(1);}
$root = $doc->getElementsByTagName('testsuite')[0];
if (!$root || !$root->hasAttribute('tests')) {exit(1);}
$rows = [];
foreach ($doc->getElementsByTagName('testcase') as $case) {
    $id = hash("sha256", $case->getAttribute('classname')."\0".$case->getAttribute('class')."\0".$case->getAttribute('name'));
    if (isset($rows[$id]) || !$case->hasAttribute("name")) {exit(1);}
    $state = 'pass';
    foreach ($case->childNodes as $part) {
        if ($part->nodeType !== XML_ELEMENT_NODE || in_array($part->nodeName, ['system-out', 'system-err'], true)) {continue;}
        if ($state !== 'pass' || !in_array($part->nodeName, ['failure','error','skipped','warning'], true)) {exit(1);}
        $state = $part->nodeName;
    }
    $rows[$id] = $state;
}
ksort($rows);
echo json_encode(["observed", (int)getenv('TEST_EXIT'), (int)$root->getAttribute('tests'), $rows], JSON_THROW_ON_ERROR), PHP_EOL;
PHP
    fi
    if test -f /tmp/ordinary.xml; then unlink /tmp/ordinary.xml; fi
done
"""


def script(changed: dict[str, bytes]) -> bytes:
    paths = sorted(changed)
    if len(paths) != 2 or not all(SOURCE_PATH.fullmatch(p) for p in paths):
        raise ValueError("Expected two tracked production paths")
    tests = ["tests/" + p[4:-4] + "Test.php" for p in paths]
    checks = "\n        ".join(f"echo '{sha256(changed[p])}  {p}' | sha256sum --status -c -" for p in paths)
    return (
        SCRIPT.replace("@sources@", " ".join(paths))
        .replace("@checks@", checks)
        .replace("@tests@", " ".join(tests))
        .encode()
    )


def inspect(raw: bytes) -> dict[str, Any]:
    """Bind the runner and both file outcomes. Never count absent reports as clean tests."""
    version, *lines = raw.decode().splitlines()
    match = re.fullmatch(r"PHPUnit ([0-9]+\.[0-9]+\.[0-9]+) by Sebastian Bergmann and contributors\.", version)
    if not match or len(lines) != 2:
        raise ValueError("Invalid runner report")
    files: list[dict[str, Any]] = []
    for line in lines:
        row = strict_json(line)
        if row == ["missing"]:
            files.append({"state": "missing"})
        elif (
            isinstance(row, list)
            and len(row) == 2
            and row[0] == "incomplete"
            and type(row[1]) is int
            and 0 <= row[1] <= 255
        ):
            files.append({"state": "incomplete", "exit": row[1]})
        else:
            if not isinstance(row, list) or len(row) != 4 or row[0] != "observed":
                raise ValueError("Unknown observation")
            _, code, total, cases = row
            if (
                type(code) is not int
                or not 0 <= code < 124
                or type(total) is not int
                or total < 1
                or not isinstance(cases, dict)
                or len(cases) != total
                or not all(re.fullmatch("[0-9a-f]{64}", name) for name in cases)
                or not set(cases.values()) <= {"pass", "failure", "error", "skipped", "warning"}
            ):
                raise ValueError("Incomplete test identities")
            states = list(cases.values())
            files.append(
                {
                    "state": "observed",
                    "exit": code,
                    "tests": total,
                    "counts": {name: states.count(name) for name in sorted(set(states))},
                    "identities_sha256": sha256(encode(sorted(cases))),
                    "cases_sha256": sha256(encode(cases)),
                }
            )
    return {"version": match[1], "files": files}


def format_control(files: dict[str, str]) -> tuple[bytes, dict[str, bytes]]:
    """Change one public format name. Check a second, unmodified module as a sentinel."""
    target = "src/Console/Report/FixReport/GitlabReporter.php"
    sentinel = "src/Console/Command/FixCommand.php"
    (old,) = (line for line in files[target].splitlines(keepends=True) if line.strip() == "return 'gitlab';")
    wrong = old.replace("'gitlab'", "'incorrect-format'")
    edit = f"{target}\n{BEGIN}{old}{DIVIDER}{wrong}{END}".encode()
    patch, changed = render(edit, files, {target: [files[target]]})
    if changed != {target: files[target].replace(old, wrong).encode()}:
        raise ValueError("Unexpected control edit")
    return patch, {**changed, sentinel: files[sentinel].encode()}


def clean(report: dict[str, Any]) -> bool:
    return all(f["state"] == "observed" and f["exit"] == 0 and set(f["counts"]) == {"pass"} for f in report["files"])


def detected(before: dict[str, Any], after: dict[str, Any]) -> bool:
    """A missing case, setup error or a change to the sentinel cannot demonstrate detection."""
    fixed, reporter = before["files"]
    same, faulty = after["files"]
    return (
        clean(before)
        and before["version"] == after["version"]
        and fixed == same
        and faulty["state"] == "observed"
        and reporter["identities_sha256"] == faulty["identities_sha256"]
        and faulty["exit"] == 1
        and faulty["counts"].get("failure") == 1
        and set(faulty["counts"]) <= {"failure", "pass"}
    )


def execute(args: argparse.Namespace) -> dict[str, Any]:
    protocol, _, cases = study.cohort(PLANS)
    if args.task not in protocol["plans"]:
        raise ValueError("Unassigned issue")
    case = cases[args.task]
    base = case["inputs"]["base_commit"]
    issue = repair.project_issue(args.parquet, args.task, base, case["issue_sha256"])
    engine = repair.environment(args.output, args.runtime, case)
    archive = export_sources(engine("base"), base)
    files = sources(archive, case["source_sha256"])
    if args.control == "format":
        patch, changed = format_control(files)
    else:
        shown = select(issue, files)
        patch, changed = render(repair.unchanged_edit(files, shown), files, shown)
    runner = script(changed)
    logs = controls(engine("ordinary"), base, runner, patch)
    before = inspect(logs["unchanged"].read_bytes())
    after = inspect(logs["reference"].read_bytes())
    result: dict[str, Any] = {
        "scope": "ordinary_project_tests",
        "control": args.control,
        "task": args.task,
        "base_commit": base,
        "issue_sha256": case["issue_sha256"],
        "archive_sha256": case["source_sha256"],
        "edit_sha256": sha256(patch),
        "runner_sha256": sha256(runner),
        "unchanged": before,
        "edited": after,
        "same": before == after,
    }
    if args.control == "format":
        result["detected"] = detected(before, after)
    else:
        result["all_clean"] = before == after and clean(before)
    write_json(args.output / "result.json", result)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--task", choices=publisher.TRANSFER_CASES, required=True)
    parser.add_argument("--control", choices=("neutral", "format"), default="neutral")
    for name in ("parquet", "runtime", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Incomplete ordinary test observation.")
        return 1
    print(encode({"ok": True, **result} if args.json else result).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
