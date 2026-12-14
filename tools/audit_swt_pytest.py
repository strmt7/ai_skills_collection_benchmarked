"""Reconcile SWT-Bench 1.3.0 SQLFluff reports with both native pytest summaries."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

if __name__ == "__main__" and sys.flags.safe_path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from _trial_protocol import relative_path
from _trial_transcript import strict_json

_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_RESULT = re.compile(r"(PASSED|FAILED) (.+)")
_TOTAL = re.compile(r"=+ (.+) in [0-9]+(?:\.[0-9]+)?s(?: \([0-9:]+\))? =+")
_NODE = re.compile(r"([\w./-]+\.py)(?:::[\w.]+)+(?:\[.*\])?", re.ASCII)
_STATUS = {"PASSED": "PASS", "FAILED": "FAIL"}


def _label(value: Any) -> str:
    if not isinstance(value, str) or not _LABEL.fullmatch(value):
        raise ValueError("Invalid run, case or model label")
    return relative_path(value)


def _node(status: str, text: str, paths: set[str]) -> str:
    # A parameter itself can contain " - ". Never guess which suffix pytest added.
    if len(text) > 8192 or text.count(" - ") > 32:
        raise ValueError("Unsupported pytest identity length or failure detail")
    candidates = [text]
    if status == "FAILED":
        candidates.extend(text[: m.start()] for m in re.finditer(" - ", text))
    nodes = [name for name in candidates if (match := _NODE.fullmatch(name)) and match[1] in paths]
    if len(nodes) != 1 or not nodes[0].isprintable():
        raise ValueError("Ambiguous, missing or out-of-scope pytest identity")
    return nodes[0]


def _totals(text: str, observed: Counter[str]) -> None:
    counts: dict[str, int] = {}
    for item in text.split(", "):
        match = re.fullmatch(r"([1-9]\d*) (passed|failed|warnings?)", item)
        if not match or match[2].rstrip("s") in counts:
            raise ValueError("Unsupported pytest outcome or repeated total")
        counts[match[2].rstrip("s")] = int(match[1])
    counts.pop("warning", None)
    if counts != observed:
        raise ValueError("Pytest totals differ from the short summary")


def _summary(lines: list[str], paths: set[str]) -> dict[str, str]:
    headers = [i for i, line in enumerate(lines) if re.fullmatch(r"=+ short test summary info =+", line)]
    totals = [(i, m[1]) for i, line in enumerate(lines) if (m := _TOTAL.fullmatch(line))]
    collected = [(i, int(m[1])) for i, line in enumerate(lines) if (m := re.fullmatch(r"collected (\d+) items?", line))]
    if len(headers) != 1 or len(totals) != 1 or len(collected) != 1:
        raise ValueError("Expected one complete pytest session")
    start = headers[0]
    end, counts = totals[0]
    if not collected[0][0] < start < end or end - start - 1 != collected[0][1] or end == start + 1:
        raise ValueError("Incomplete pytest result set")
    results = {}
    for i, line in enumerate(lines):
        match = _RESULT.fullmatch(line)
        if not start < i < end:
            if match:
                raise ValueError("Test result outside the short summary")
            continue
        if not match:
            raise ValueError("Unsupported pytest short summary row")
        node = _node(match[1], match[2], paths)
        if node in results:
            raise ValueError("Duplicate pytest identity")
        results[node] = match[1]
    _totals(counts, Counter(status.lower() for status in results.values()))
    return results


def _trace(log: str, spec: dict[str, Any], patches: list[str], paths: set[str]) -> tuple[dict[str, str], bool]:
    """Bind the two test summaries to the corresponding traced Git and pytest commands."""
    command = spec["test_command"]
    if not isinstance(command, str) or " -m pytest " not in command:
        raise ValueError("Expected publisher pytest command")
    lines = log.splitlines()
    markers = [
        "+ " + " ".join(command.split()),
        "+ git checkout " + spec["base_commit"],
        "+ git apply /root/pre_state.patch",
    ]
    if any(lines.count(marker) != 1 for marker in markers):
        raise ValueError("Missing or repeated native command")
    start, checkout, reset = map(lines.index, markers)
    if any(_RESULT.fullmatch(line) for i, line in enumerate(lines) if i <= start or i >= checkout):
        raise ValueError("Unexpected test outcome outside the traced pytest invocation")
    if not start < checkout < reset:
        raise ValueError("Incorrect command order")
    apply = [i for i, line in enumerate(lines) if line == "+ git apply -v -"]
    if len(apply) != len(patches) or apply[-1] >= start:
        raise ValueError("Patch application count or order differs")
    for patch, first, last in zip(patches, apply, [*apply[1:], start], strict=True):
        expected = re.findall(r"^diff --git a/\S+ b/(\S+)$", patch, re.M)
        applied = [
            m[1] for line in lines[first + 1 : last] if (m := re.fullmatch(r"Applied patch (.+) cleanly\.", line))
        ]
        if (
            not expected
            or sorted(expected) != sorted(applied)
            or len(expected) != len(re.findall("^diff --git ", patch, re.M))
        ):
            raise ValueError("Native log does not confirm clean patch application")
    return _summary(lines[start + 1 : checkout], paths), any(line.startswith("error:") for line in lines[reset + 1 :])


def _transitions(before: dict[str, str], after: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    if before.keys() != after.keys():
        raise ValueError("Test identities changed across revisions")
    full = {node: f"{_STATUS[status]}_TO_{_STATUS[after[node]]}" for node, status in before.items()}
    projected: dict[str, str] = {}
    for node, change in full.items():
        # The publisher keeps only the second whitespace-delimited token.
        short = node.split()[0]
        if projected.setdefault(short, change) != change:
            raise ValueError("Publisher identifier collision hides incompatible transitions")
    return full, projected


def _groups(raw: Any) -> dict[str, set[str]]:
    expected = {"FAIL_TO_PASS", "PASS_TO_PASS", "PASS_TO_FAIL", "FAIL_TO_FAIL", "UNMATCHED"}
    if not isinstance(raw, dict) or raw.keys() != expected:
        raise ValueError("Unexpected transition groups")
    groups: dict[str, set[str]] = {}
    seen: set[str] = set()
    for change, nodes in raw.items():
        if not isinstance(nodes, list) or not all(isinstance(n, str) and n.strip() for n in nodes):
            raise ValueError("Invalid transition list")
        values = set(nodes)
        if len(values) != len(nodes) or seen.intersection(values):
            raise ValueError("Duplicate transition identity")
        groups[change] = values
        seen.update(values)
    return groups


def _reconcile(report: dict[str, Any], projected: dict[str, str]) -> None:
    if (
        report["patch_is_None"] is not False
        or report["patch_exists"] is not True
        or report["patch_successfully_applied"] is not True
    ):
        raise ValueError("Publisher did not confirm patch application")
    base, pred = _groups(report["tests_base"]), _groups(report["tests_pred"])
    if {node: k for k, values in pred.items() for node in values} != projected:
        raise ValueError("Publisher transitions disagree with native summaries")
    added = len(pred["FAIL_TO_PASS"] - base["FAIL_TO_PASS"])
    resolved = (
        pred["FAIL_TO_PASS"] > base["FAIL_TO_PASS"]
        and pred["PASS_TO_FAIL"] <= base["PASS_TO_FAIL"]
        and pred["FAIL_TO_FAIL"] <= base["FAIL_TO_FAIL"]
    )
    if type(report["added_f2p"]) is not int or report["added_f2p"] != added or report["resolved"] is not resolved:
        raise ValueError("Publisher resolution disagrees with reported transitions")


def audit(
    logs: Path, run_id: str, prediction: Path, prediction_sha256: str, base_commit: str, fix_sha256: str
) -> dict[str, Any]:
    """Cross-check a single test prediction against the publisher's retained run."""
    root = logs.resolve(strict=True) / _label(run_id)
    if prediction.resolve(strict=True).is_relative_to(root):
        raise ValueError("Keep the independent prediction outside the publisher run")
    digests: dict[str, str] = {}

    def read(path: Path, limit: int = 16 * 1024**2) -> bytes:
        if path != prediction and path.resolve(strict=True) != path:
            raise ValueError("Expected native log files without redirected paths")
        if not path.is_file() or path.stat().st_size > limit:
            raise ValueError("Expected bounded regular evidence file")
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("Oversized evidence")
        digests[path.relative_to(root).as_posix() if path != prediction else "prediction"] = hashlib.sha256(
            raw
        ).hexdigest()
        return raw

    raw = read(prediction, 8 * 1024**2)
    if digests["prediction"] != prediction_sha256 or not re.fullmatch("[0-9a-f]{40}", base_commit):
        raise ValueError("Prediction digest or base revision mismatch")
    rows = strict_json(raw)
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ValueError("Expected one prediction")
    row = rows[0]
    task, label = _label(row["instance_id"]), _label(row["model_name_or_path"])
    patch = row["model_patch"]
    if not isinstance(patch, str) or not patch.strip():
        raise ValueError("Empty prediction")
    paths = {relative_path(p) for p in re.findall(r"^diff --git a/([\w./-]+\.py) b/\1$", patch, re.M | re.ASCII)}
    if not paths or len(paths) > 64 or len(paths) != len(re.findall("^diff --git ", patch, re.M)):
        raise ValueError("Expected vanilla test prediction")
    results = {}
    resets = []
    specs = []
    expected = {
        "instance_id": task,
        "run_id": run_id,
        "repo": "sqlfluff/sqlfluff",
        "exec_mode": "unit_test",
        "base_commit": base_commit,
        "test_directives": sorted(paths),
    }
    for phase in ("pre", "post"):
        name = f"pred_{phase}__{label}"
        folder = root / name / task
        spec = strict_json(read(folder / "exec_spec.json"))
        if not isinstance(spec, dict):
            raise ValueError("Invalid execution record")
        patches = spec.pop("patch_list")
        if not isinstance(patches, list) or not patches or not all(isinstance(p, str) for p in patches):
            raise ValueError("Invalid patch sequence")
        if spec.pop("patch_id") != name or any(spec.get(k) != v for k, v in expected.items()):
            raise ValueError("Different execution identity, base or selected tests")
        if patches[-1] != patch or read(folder / "model_patch.diff") != patch.encode():
            raise ValueError("Different test patch")
        if phase == "pre" and len(patches) != 1:
            raise ValueError("Unexpected starting patch")
        if phase == "post" and (
            len(patches) != 2 or not patches[0].strip() or hashlib.sha256(patches[0].encode()).hexdigest() != fix_sha256
        ):
            raise ValueError("Missing or different publisher fix")
        specs.append(json.dumps(spec, sort_keys=True, allow_nan=False))
        log = read(folder / "test_output.txt").decode("utf-8")
        results[phase], reset_error = _trace(log, spec, patches, paths)
        if reset_error:
            resets.append(phase)
    if specs[0] != specs[1]:
        raise ValueError("Execution settings changed across revisions")
    full, projected = _transitions(results["pre"], results["post"])
    data = strict_json(read(root / label / task / "report.json"))
    if not isinstance(data, dict) or set(data) != {task} or not isinstance(data[task], dict):
        raise ValueError("Expected a single-case publisher report")
    report = data[task]
    _reconcile(report, projected)
    return dict(
        status="transitions_verified",
        instance_id=task,
        model_name_or_path=label,
        run_id=run_id,
        base_commit=base_commit,
        fix_sha256=fix_sha256,
        reported_resolved=report["resolved"],
        full_transitions_sha256=hashlib.sha256(
            json.dumps(full, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        reported_added_f2p=report["added_f2p"],
        execution_qualified=False,
        distinct_tests=len(full),
        publisher_ids=len(projected),
        transitions=dict(Counter(full.values())),
        reset_error_phases=resets,
        sha256=digests,
    )


def build_parser() -> argparse.ArgumentParser:
    """Declare the run identity and separately retained grading inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--prediction", type=Path, required=True)
    for field in ("run-id", "prediction-sha256", "base-commit", "fix-sha256"):
        parser.add_argument("--" + field, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Return a machine-readable audit for either publisher outcome."""
    try:
        result = audit(**vars(build_parser().parse_args(argv)))
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(json.dumps({"status": "unverified", "error": str(error)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
