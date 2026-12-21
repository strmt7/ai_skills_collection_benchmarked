"""Verify intact pytest runs separately from the publisher's filtered TestGenEval grades."""

from __future__ import annotations

import argparse
import io
import json
import re
import tarfile
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

import validate_testgeneval_guidance as history
from validate_testgeneval_guidance import decode, digest, require, same

Record = dict[str, Any]
STUDY = history.ROOT.parent / "2026-12-15/testgeneval-intact-files"
ARCHIVE = "b4bdb3b5161303a40c9630f23d6bca680ab20963b1b16fc1a89a354d716a86e4"
SCHEDULE = "925f22d4d8a9277e67f8617c6b2cb117e9506b5b950a43c353f7628050b82b62"
CONTROLS = {
    "ok": (0, 1, {"setup.passed": 1, "call.passed": 1, "teardown.passed": 1}),
    "mixed": (1, 3, {"setup.passed": 3, "call.passed": 1, "call.failed": 1, "call.skipped": 1, "teardown.passed": 3}),
    "broken": (2, 0, {"collection.failed": 1}),
    "empty": (5, 0, {}),
}


def _packet(files: dict[str, bytes]) -> Record:
    """Reconstruct exactly the deterministic input accepted by the staging process."""
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, raw in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.size = len(raw)
            member.mode = 0o444
            archive.addfile(member, io.BytesIO(raw))
    return {"bytes": data.tell(), "sha256": digest(data.getvalue()), "uid": 0}


def _drafts(schedule: list[Record]) -> dict[tuple[int, str], bytes]:
    """Keep the original draft lookup used by archived revision replays."""
    return _graded_drafts(schedule)[0]


def _graded_drafts(schedule: list[Record]) -> tuple[dict[tuple[int, str], bytes], dict[str, Record]]:
    """Recover every draft from the verified response, retaining repeated predictions."""
    drafts = {}
    grades = {}
    slots = iter(sorted(schedule, key=lambda row: history.STUDIES.index(row["study"])))
    for index, name in enumerate(history.STUDIES, 1):
        path = history.ROOT / name
        verified = history.check_study(path)["diagnostics"]
        data = history.evidence(path, decode((path / "manifest.json").read_bytes()))
        for case, block in enumerate(decode((path / "observations.json").read_bytes())["blocks"], 1):
            for arm in block["order"]:
                slot = next(slots, {})
                key = f"case-{case}/{arm}"
                label = f"s{index}-{arm.lower()}"
                same(
                    [slot[k] for k in ("study", "case", "arm", "name", "task", "draft_sha256")],
                    [name, case, arm, label, block["task"], verified[key]["prediction_sha256"]],
                    "attempt schedule",
                )
                message = decode(data[f"{key}/response.json"])["message"]["content"]
                parts = message.replace("```python", "```").split("```", 2)
                prediction = parts[1] if len(parts) > 1 else "compilation error"
                drafts[case, label] = prediction.encode()
                same(digest(prediction.encode()), slot["draft_sha256"], "extracted submission")
                grades[f"case-{case}/{label}"] = {
                    field: verified[key].get(field) for field in ("file_compiles", "rebuilt_pass", "unfiltered_pass")
                }
    same(len(drafts), len(schedule), "schedule length")
    return drafts, grades


def _grade_counts(rows: list[Record]) -> Record:
    intact = [row["outcome"] in ("clean", "passed_with_exclusions") for row in rows]
    return {
        "total": len(rows),
        "rebuilt_pass": sum(row["rebuilt_pass"] for row in rows),
        "intact_pass": sum(intact),
        "unfiltered_pass": sum(row["unfiltered_pass"] for row in rows),
        "rebuilt_pass_intact_fail": sum(row["rebuilt_pass"] and not ok for row, ok in zip(rows, intact, strict=True)),
        "rebuilt_pass_uncompilable": sum(row["rebuilt_pass"] and not row["file_compiles"] for row in rows),
    }


def compare_grades(schedule: list[Record], results: dict[str, Record]) -> Record:
    """Keep every attempt and summarize repeated predictions only when the grades agree."""
    groups: dict[tuple[str, ...], list[str]] = {}
    fields = ("file_compiles", "rebuilt_pass", "unfiltered_pass")
    keys = [f"case-{slot['case']}/{slot['name']}" for slot in schedule]
    same(sorted(keys), sorted(results), "grade roster")
    for key, slot in zip(keys, schedule, strict=True):
        row = results[key]
        same(row["draft_sha256"], slot["draft_sha256"], "graded prediction")
        require(all(type(row.get(field)) is bool for field in fields), f"Missing or invalid grade for {key}")
        identity = tuple(slot[k] for k in ("project", "task", "base", "patch", "image", "draft_sha256"))
        groups.setdefault((*identity, row["python"], row["pytest"]), []).append(key)
    repeats = sorted(sorted(group) for group in groups.values() if len(group) > 1)
    conflicts = [
        group
        for group in repeats
        if len({tuple(results[key][field] for field in (*fields, "outcome")) for key in group}) != 1
    ]
    return {
        "attempts": _grade_counts(list(results.values())),
        "distinct": None if conflicts else _grade_counts([results[group[0]] for group in groups.values()]),
        "repeats": repeats,
        "conflicts": conflicts,
    }


def _terminal_counts(output: bytes) -> Counter[str]:
    """Read the final pytest count line independently of the observer."""
    line = output.decode().strip().rpartition("\n")[2]
    result = re.fullmatch(r"(.+?) in [0-9]+(?:\.[0-9]+)?(?:s| seconds)", line)
    if not result:
        raise ValueError("Missing pytest totals")
    counts: Counter[str] = Counter()
    if result[1] == "no tests ran":
        return counts
    for part in result[1].split(", "):
        item = re.fullmatch(r"([1-9][0-9]*) (passed|failed|skipped|xfailed|xpassed|deselected|errors?|warnings?)", part)
        if not item:
            raise ValueError("Unsupported pytest count")
        key = item[2].removesuffix("s")
        require(key not in counts, "Repeated pytest count")
        counts[key] = int(item[1])
    counts.pop("warning", None)
    return counts


def classify(summary: Record, code: int, terminal: Counter[str]) -> str:
    """Reconcile the observer with the process and pytest terminal report.

    Parameters
    ----------
    summary : dict
        Phase counts and bounded failure samples for one serial invocation.
    code : int
        Exit code recorded outside the test process.
    terminal : Counter
        Outcomes in pytest's terminal summary, excluding warnings.

    Returns
    -------
    str
        Distinguishes clean runs, partial success, no passing calls, empty
        collections, collection errors and execution failures.

    Raises
    ------
    ValueError
        If counts disagree, execution is incomplete or an exit is unexplained.
    """
    same(summary["exit_code"], code, "observer exit")
    require(type(code) is int and summary["collection_finished"] is True, "Incomplete session")
    events = summary["events"]
    n = summary["selected"]
    excluded = summary["deselected"]
    require(type(n) is int and n >= 0 and type(excluded) is int and excluded >= 0, "Invalid roster")
    counts: Counter[str] = Counter()
    phases: Counter[str] = Counter()
    if excluded:
        counts["deselected"] = excluded
    for event, count in events.items():
        phase, outcome = event.split(".")
        require(type(count) is int and count > 0, "Invalid phase count")
        require(
            phase in ("collection", "setup", "call", "teardown")
            and outcome in ("passed", "failed", "skipped", "xfailed", "xpassed"),
            "Unexpected event",
        )
        if phase == "collection":
            require(outcome in ("failed", "skipped"), "Unexpected collection event")
        phases[phase] += count
        if outcome == "failed" and phase != "call":
            counts["error"] += count
        elif phase == "call" or outcome != "passed":
            counts[outcome] += count
    same(dict(counts), dict(terminal), "pytest totals")
    failures = sum(events.get(f"{phase}.failed", 0) for phase in ("setup", "call", "teardown"))
    examples = summary["failures"]
    same(len(examples), min(12, failures), "failure samples")
    same(summary["omitted_failures"], failures - len(examples), "omitted failures")
    seen: set[tuple[int, str]] = set()
    sampled: Counter[str] = Counter()
    for example in examples:
        pair = (example["item"], example["phase"])
        require(
            type(example["item"]) is int
            and 1 <= example["item"] <= n
            and example["phase"] in ("setup", "call", "teardown")
            and pair not in seen
            and events.get(pair[1] + ".failed", 0) > sampled[pair[1]],
            "Invalid failure location",
        )
        seen.add(pair)
        sampled[pair[1]] += 1
    if events.get("collection.failed"):
        require(
            code == 2 and phases["setup"] == phases["call"] == phases["teardown"] == 0,
            "Contradictory collection failure",
        )
        return "collection_error"
    same([phases[p] for p in ("setup", "call", "teardown")], [n, events.get("setup.passed", 0), n], "executed phases")
    if not n:
        same(code, 5, "empty exit")
        return "empty"
    if failures:
        same(code, 1, "failure exit")
        return "failed"
    same(code, 0, "successful exit")
    if not counts["passed"]:
        return "no_passes"
    return "clean" if counts == {"passed": n} else "passed_with_exclusions"


_PASS = ("setup.passed", "call.passed", "teardown.passed")
_FAIL = ("setup.passed", "call.failed", "teardown.passed")


def _item_phases(report: Record) -> dict[str, tuple[str, ...]]:
    """Recover ordered item phases from a reconciled whole-file run."""
    items = report.get("items")
    if not isinstance(items, list) or len(items) != report["selected"]:
        raise ValueError("Missing item records")
    outcomes: dict[str, tuple[str, ...]] = {}
    counts: Counter[str] = Counter()
    for row in items:
        require(isinstance(row, list) and len(row) == 2, "Malformed item record")
        identity, events = row
        require(
            isinstance(identity, str)
            and re.fullmatch("[a-f0-9]{64}", identity) is not None
            and identity not in outcomes,
            "Invalid or repeated item",
        )
        require(
            isinstance(events, list) and bool(events) and all(isinstance(e, str) for e in events), "Invalid item events"
        )
        ran = events[0] == "setup.passed"
        phases = ["setup", "call", "teardown"] if ran else ["setup", "teardown"]
        same([event.partition(".")[0] for event in events], phases, "item phases")
        counts.update(events)
        outcomes[identity] = tuple(events)
    same(dict(counts), report["events"], "item totals")
    for failure in report["failures"]:
        require(failure["phase"] + ".failed" in items[failure["item"] - 1][1], "Misattributed failure")
    return outcomes


def _executed_items(report: Record) -> dict[str, tuple[str, ...]]:
    require(
        report["outcome"] in {"clean", "failed", "passed_with_exclusions", "no_passes"} and report["selected"] > 0,
        "No execution",
    )
    require(
        not report["deselected"] and not any(k.startswith("collection.") for k in report["events"]),
        "Partial roster",
    )
    return _item_phases(report)


def fault_detections(reference: Record, altered: Record) -> list[str]:
    """Return item IDs that passed before fault injection and failed afterwards.

    Supply reconciled runs of identical tests against a separately verified
    reference and single fault. This measures sensitivity to that change only.
    Reject incomparable runs so missing evidence cannot become zero detections.
    A failure on both versions supplies no evidence of detection.
    """
    before, after = _executed_items(reference), _executed_items(altered)
    draft = reference.get("draft_sha256")
    require(
        isinstance(draft, str)
        and re.fullmatch("[a-f0-9]{64}", draft) is not None
        and draft == altered.get("draft_sha256"),
        "Fault comparison requires identical draft bytes",
    )
    require(before.keys() == after.keys(), "Fault changed the test roster")
    require(
        all(run.get("execution_order_changed", False) is False for run in (reference, altered))
        and list(before) == list(after),
        "Fault comparison requires identical serial test order",
    )
    for phases in (before, after):
        require(
            all(events in (_PASS, _FAIL) for events in phases.values()), "Fault pair has exclusions or fixture errors"
        )
    return sorted(key for key, events in before.items() if events == _PASS and after[key] == _FAIL)


def compare_faults(
    before: Record, before_faults: dict[str, Record], after: Record, after_faults: dict[str, Record]
) -> Record:
    """Compare two drafts against the same independently verified, named faults.

    A fault remains detected if any test still witnesses it. Retain all node
    IDs so a replacement witness can be distinguished from a lost detection.
    Never drop a fault from the denominator when its evidence is incomplete.
    """
    require(
        bool(before_faults)
        and before_faults.keys() == after_faults.keys()
        and all(isinstance(name, str) and name and name == name.strip() for name in before_faults),
        "Expected the same nonempty set of named faults",
    )
    witnesses = {
        name: {
            "before": fault_detections(before, before_faults[name]),
            "after": fault_detections(after, after_faults[name]),
        }
        for name in sorted(before_faults)
    }
    return {
        "lost_faults": [name for name, row in witnesses.items() if row["before"] and not row["after"]],
        "gained_faults": [name for name, row in witnesses.items() if row["after"] and not row["before"]],
        "witnesses": witnesses,
    }


def compare_items(before: Record, after: Record) -> Record:
    """Compare two reconciled executions of the same draft path by pytest node identity.

    Use results from _run with item tracking enabled. Partial collection and
    deselection make a complete comparison impossible. A skip, fixture error
    or removed item loses an earlier pass. Retained passes cannot establish
    assertion strength or semantic equivalence. Report every changed phase
    sequence separately, including skips or fixture failures on tests that
    never passed. Only opposite call outcomes with clean fixtures qualify
    as new call failures and repairs.
    """
    previous, current = _executed_items(before), _executed_items(after)
    passed = {key for key, events in previous.items() if events == _PASS}
    now = {key for key, events in current.items() if events == _PASS}
    return {
        "added": sorted(current.keys() - previous.keys()),
        "removed": sorted(previous.keys() - current.keys()),
        "lost_passes": sorted(passed - now),
        "new_call_failures": sorted(key for key in passed if current.get(key) == _FAIL),
        "repaired_calls": sorted(key for key in now if previous.get(key) == _FAIL),
        "retained_passes": len(passed & now),
        "phase_changes": {
            key: {"before": list(previous.get(key, ())), "after": list(current.get(key, ()))}
            for key in sorted(previous.keys() | current.keys())
            if previous.get(key) != current.get(key)
        },
    }


def _run(data: dict[str, bytes], prefix: str, packet: Record, task: Record, image: Record) -> Record:
    """Match native stdout, process outcome and project identity to the same input packet."""
    evidence = decode(data[prefix + "record.json"])
    process = evidence["process"]
    same(evidence["image_id"], image["image_id"], "testbed image")
    same(
        evidence["cleanup"],
        {"lease_stage": "closed", "owned_client_processes_after_cleanup": 0, "owned_containers_after_cleanup": 0},
        "runner cleanup",
    )
    same(evidence["ack"], packet, "input packet")
    same(
        [
            process[k]
            for k in (
                "termination_reason",
                "job_active_processes_after_cleanup",
                "kill_on_close",
                "assigned_before_resume",
            )
        ],
        [None, 0, True, True],
        "process completion",
    )
    out = data[prefix + "stdout.native"]
    err = data[prefix + "stderr.native"]
    same(
        [digest(out), digest(err), len(out) + len(err)],
        [evidence["stdout_sha256"], evidence["stderr_sha256"], process["output_bytes"]],
        "native streams",
    )
    require(out.count(b"\nINTACT ") == 1, "Expected a single observer record")
    terminal, raw = out.split(b"\nINTACT ")
    result = decode(raw)
    same(result["task"], task["id"], "observed task")
    same(result["draft_sha256"], task["draft_sha256"], "observed bytes")
    same(result["import_origin"], task["code_file"].split("/")[0] + "/__init__.py", "project import")
    summary = result["summary"]
    outcome = classify(summary, process["exit_code"], _terminal_counts(terminal))
    return {**summary, "outcome": outcome, "python": result["python"], "pytest": result["pytest"]}


def _case(
    number: int,
    schedule: list[Record],
    drafts: dict[tuple[int, str], bytes],
    data: dict[str, bytes],
    files: dict[str, bytes],
    controls: dict[str, str],
) -> dict[str, Record]:
    project = history.FRAME[number - 1]
    with zipfile.ZipFile(history.ROOT / f"testgeneval-{project}-budget-study/evidence.zip") as archive:
        original = decode(archive.read("protocol/calibration-task.json"))
        source = archive.read("protocol/working-source.json")
        image = decode(archive.read("protocol/image-admission.json"))
    task = {k: original[k] for k in ("patch", "test_file", "code_file", "base_commit", "id")}
    same(digest(task["patch"].encode()), decode(source)["original_patch_sha256"], "project patch")
    rows = {}
    versions = set()
    inputs = {k: v.encode() for k, v in controls.items()}
    for slot in schedule:
        if slot["case"] == number:
            same(
                [slot[k] for k in ("project", "task", "image", "base", "patch")],
                [project, task["id"], image["reference"], task["base_commit"], digest(task["patch"].encode())],
                "project inputs",
            )
            inputs[slot["name"]] = drafts[number, slot["name"]]
    for name, draft in inputs.items():
        task["draft_sha256"] = digest(draft)
        packet = _packet(
            {
                **files,
                "working-source.json": source,
                "draft.py": draft,
                "task.json": json.dumps(task, sort_keys=True).encode(),
            }
        )
        key = f"case-{number}/{name}"
        row = _run(data, key + "/", packet, task, image)
        versions.add((row["python"], row["pytest"]))
        if name in CONTROLS:
            same([row[k] for k in ("exit_code", "selected", "events")], list(CONTROLS[name]), "runner control")
            if name == "mixed":
                same(
                    row["failures"],
                    [{"item": 1, "phase": "call", "error": "AssertionError", "line": 2}],
                    "failure location",
                )
        else:
            rows[key] = {"draft_sha256": task["draft_sha256"], "project": project, **row}
    same(len(versions), 1, "testbed versions")
    return rows


def failure_excerpt(draft: bytes, observation: dict[str, Any]) -> dict[str, Any] | None:
    """Locate a diagnosed physical line without guessing from test order.

    Use a verified execution record bound to the exact input file. During
    collection, locate syntax errors with the current interpreter without
    importing the submission. A missing frame or oversized anchor yields
    no excerpt. The result contains untrusted submitted text only.
    """
    if digest(draft) != observation["draft_sha256"]:
        raise ValueError("Draft changed after observation")
    if observation["outcome"] == "collection_error":
        try:
            compile(draft.decode("utf-8"), "<draft>", "exec", dont_inherit=True)
        except SyntaxError as exc:
            line = exc.lineno
        else:
            return None
    elif observation["outcome"] == "failed" and observation["failures"]:
        line = observation["failures"][0]["line"]
    else:
        return None
    if line is None:
        return None
    if type(line) is not int or line < 1:
        raise ValueError("Expected a one-based diagnostic location")
    # Python recognizes LF, CR and CRLF, not every separator in str.splitlines().
    lines = draft.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if line > len(lines):
        raise ValueError("Diagnostic outside the submitted file")
    index = line - 1
    if len(lines[index].encode()) > 512:
        return None
    start, stop = index, index + 1
    for _ in range(2):
        if start > 0 and len(lines[start - 1].encode()) <= 512:
            start -= 1
        if stop < len(lines) and len(lines[stop].encode()) <= 512:
            stop += 1
    return {"first_line": start + 1, "failure_line": line, "lines": lines[start:stop]}


def verify(folder: Path = STUDY, *, focus: str | None = None) -> Record:
    """Replay the frozen comparison offline without executing any prediction.

    Parameters
    ----------
    folder : Path
        Study directory with the immutable schedule, runner and evidence.
    focus : str, optional
        Report only this attempt and its first failure after verifying the full archive.

    Returns
    -------
    dict
        Per-attempt observations and counts by original study.

    Raises
    ------
    ValueError
        If a source, control, attempt or process observation disagrees.
    """
    raw = (folder / "schedule.json").read_bytes()
    same(digest(raw), SCHEDULE, "frozen schedule")
    plan = decode(raw)
    schedule = plan["schedule"]
    drafts, grades = _graded_drafts(schedule)
    archive_path = folder / "native.zip"
    require(archive_path.stat().st_size <= 2**21, "Oversized archive")
    same(digest(archive_path.read_bytes()), ARCHIVE, "archived observations")
    with zipfile.ZipFile(archive_path) as archive:
        expected = {"observer.py"}
        for n in range(1, len(history.FRAME) + 1):
            names = list(CONTROLS) + [row["name"] for row in schedule if row["case"] == n]
            expected.update(
                f"case-{n}/{name}/{leaf}"
                for name in names
                for leaf in ("record.json", "stdout.native", "stderr.native")
            )
        same(sorted(archive.namelist()), sorted(expected), "native roster")
        require(sum(m.file_size for m in archive.infolist()) <= 4 * 1024**2, "Oversized transcript")
        data = {name: archive.read(name) for name in expected}
    files = {"observer.py": data.pop("observer.py"), "inside.py": (folder / "inside.py").read_bytes()}
    same(digest(files["observer.py"]), plan["sources"]["tools/_pytest_feedback.py"], "observer")
    same(digest(files["inside.py"]), plan["inside_sha256"], "runner")
    results = {}
    for n in range(1, len(history.FRAME) + 1):
        results.update(_case(n, schedule, drafts, data, files, plan["controls"]))
    same(len(results), len(schedule), "attempt count")
    for key, row in results.items():
        row.update(grades[key])
    comparison = compare_grades(schedule, results)
    if focus is not None:
        require(focus in results, "Unknown attempt. Choose a key from the JSON attempts object.")
        row = results[focus]
        case, label = focus.split("/")
        excerpt = failure_excerpt(drafts[int(case.removeprefix("case-")), label], row)
        return {
            "attempt": focus,
            "project": row["project"],
            "draft_sha256": row["draft_sha256"],
            "outcome": row["outcome"],
            "first_failure": next(iter(row["failures"]), None),
            "excerpt": excerpt,
        }
    studies = {}
    for name in history.STUDIES:
        rows = [results[f"case-{s['case']}/{s['name']}"] for s in schedule if s["study"] == name]
        outcomes = Counter(row["outcome"] for row in rows)
        studies[name] = {
            "scheduled": len(rows),
            "passed": outcomes["clean"] + outcomes["passed_with_exclusions"],
            "outcomes": dict(outcomes),
            "phase_totals": dict(sum((Counter(row["events"]) for row in rows), Counter())),
            "sampled_errors": dict(Counter(failure["error"] for row in rows for failure in row["failures"])),
            "omitted_failures": sum(row["omitted_failures"] for row in rows),
        }
    return {
        "studies": studies,
        "unique_files": len(set(drafts.values())),
        "comparison": comparison,
        "attempts": results,
    }


def build_parser() -> argparse.ArgumentParser:
    """Describe the archived whole-file check.

    Returns
    -------
    argparse.ArgumentParser
        Read-only command options.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", required=True, action="store_true", help="Rebuild the observation report from the retained evidence"
    )
    parser.add_argument("--json", action="store_true", help="Include per-file observations")
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--focus", metavar="ATTEMPT", help="Show one diagnostic and bounded draft excerpt as JSON")
    view.add_argument("--summary", action="store_true", help="Show study totals and grade comparisons as compact JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Validate intact-file evidence without running the container engine.

    Parameters
    ----------
    argv : list[str] | None
        Command arguments or None for the process arguments.

    Returns
    -------
    int
        Zero for consistent evidence, one for missing or inconsistent evidence.
    """
    args = build_parser().parse_args(argv)
    errors = []
    report: Record = {}
    try:
        report = verify(focus=args.focus)
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        RecursionError,
        zipfile.BadZipFile,
    ) as exc:
        errors.append(str(exc))
    if args.summary:
        report.pop("attempts", None)
    if args.json or args.summary or args.focus is not None:
        print(json.dumps({"ok": not errors, "errors": errors, **report}))
    else:
        for name, row in report.get("studies", {}).items():
            print(f"{name} passed intact {row['passed']}/{row['scheduled']} times. {row['outcomes']}")
        for message in errors:
            print(message)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
