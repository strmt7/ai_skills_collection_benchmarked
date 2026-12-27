"""Reconstruct the lookup study from private sessions, editor inputs and two native grading runs."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any

import audit_muse_installed as checks
import muse_lookup as lookup
import muse_repair as repair
import qualify_swebench_multilingual as publisher
from _muse_pair import ARMS, encode, pinned, read_model, sha256
from _swebench_editor import InvalidEdit, render, select
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path


def read(path: Path) -> dict[str, Any]:
    with checked_path(path).open("rb") as stream:
        raw = stream.read(1024**2 + 1)
    if len(raw) > 1024**2 or not isinstance(data := strict_json(raw), dict):
        raise ValueError("Invalid trial record")
    return data


def require(actual: object, expected: object) -> None:
    if encode(actual) != encode(expected):
        raise ValueError("Inconsistent native evidence")


def verify_jobs(folder: Path, submissions: set[str]) -> None:
    """Every control and applied submission needs its own successful, closed execution record."""
    expected = {"base/sources", "publisher/snapshot", "publisher/reference", "publisher/unchanged"}
    for label in {"editor", *submissions}:
        expected.update((label + "/submission", label + "/snapshot"))
    paths = {
        path.relative_to(folder).as_posix().removesuffix(".process.json"): path
        for path in folder.glob("*/*.process.json")
    }
    if paths.keys() != expected:
        raise ValueError("Unexpected job inventory")
    for name, path in paths.items():
        job = read(path)
        if (
            job["assigned_before_resume"] is not True
            or job["kill_on_close"] is not True
            or job["termination_reason"] is not None
            or job["exit_code"] != 0
            or job["job_active_processes_after_cleanup"] != 0
            or not 0 < job["output_bytes"] <= job["output_limit_bytes"]
        ):
            raise ValueError("Incomplete execution")
        if not name.endswith("/snapshot"):
            artifact = folder / (name + (".tar.gz" if name == "base/sources" else ".log"))
            require(checked_path(artifact).stat().st_size, job["output_bytes"])


def partial_log(spec: Any, log: Path, prediction: dict[str, str], files: int, grader: Any) -> dict[str, Any]:
    """Record a short parser inventory without awarding or inferring the missing results."""
    raw = log.read_bytes()
    # Read ASCII test boundaries losslessly. Never send a transcoded log to the publisher.
    text = raw.decode("utf-8", "surrogateescape")
    code, executed = publisher.test_summary(text, files)
    invalid = [line for line in text.splitlines() if any(0xDC80 <= ord(c) <= 0xDCFF for c in line)]
    if invalid:
        if not code or executed != len(spec.FAIL_TO_PASS + spec.PASS_TO_PASS):
            raise ValueError("Unexplained non-UTF-8 output")
        return {
            "test_exit": code,
            "executed": executed,
            "invalid_lines": len(invalid),
            "invalid_lines_sha256": sha256("\n".join(invalid).encode("utf-8", "surrogateescape")),
        }
    statuses, found = grader.get_logs_eval(spec, str(log))
    report = grader.get_eval_report(spec, prediction, str(log), True)[spec.instance_id]
    declared = set(spec.FAIL_TO_PASS + spec.PASS_TO_PASS)
    if (
        not found
        or report["patch_successfully_applied"] is not True
        or type(report["resolved"]) is not bool
        or code != grader.parse_test_exit_code(raw.decode())
        or executed != len(declared)
        or not statuses
        or not statuses.keys() < declared
        or log.read_bytes() != raw
    ):
        raise ValueError("Unexplained publisher record gap")
    return {
        "publisher_resolved": report["resolved"],
        "test_exit": code,
        "executed": executed,
        "parsed": len(statuses),
        "statuses": dict(Counter(statuses.values())),
        "missing_fixes": len(set(spec.FAIL_TO_PASS) - statuses.keys()),
        "missing_preservation": len(set(spec.PASS_TO_PASS) - statuses.keys()),
        "case_status_sha256": publisher.fingerprint(statuses),
    }


@dataclass(frozen=True)
class Native:
    spec: Any
    case: dict[str, Any]
    files: dict[str, str]
    reference: str

    def submission(
        self,
        folder: Path,
        label: str,
        reply: bytes,
        shown: dict[str, list[str]],
        *,
        capture: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Derive the exact prediction from the submitted reply before rereading publisher logs."""
        if capture is not None and (folder / "submission.json").exists():
            raise ValueError("Mixed capture and grade records")
        try:
            patch, edited = render(reply, self.files, shown)
        except InvalidEdit as error:
            if any((folder / name).exists() for name in ("prediction.jsonl", "submission.json", "submission.log")):
                raise ValueError("Unexpected submission for rejected edit") from error
            if capture is not None:
                require(capture, {"submitted": False, "reason": str(error)})
            return {"submitted": False, "native": None, "reason": str(error)}, {}
        prediction = {"instance_id": self.spec.instance_id, "model_name_or_path": label, "model_patch": patch.decode()}
        require(read(folder / "prediction.jsonl"), prediction)
        log = checked_path(folder / "submission.log")
        bindings = {"log_sha256": sha256(log.read_bytes()), "files": {p: sha256(b) for p, b in edited.items()}}
        if capture is not None:
            require(capture, {"submitted": True, "patch_sha256": sha256(patch), **bindings})
        grader = import_module("swebench.harness.grading")
        try:
            observed, statuses = publisher.summarize_log(
                self.spec, log, patch.decode(), self.case["inputs"], grader, name=label
            )
        except (publisher.IncompleteLog, UnicodeDecodeError) as exc:
            if label != "Muse" or (folder / "submission.json").exists():
                raise
            gap = partial_log(self.spec, log, prediction, self.case["inputs"]["test_files"], grader)
            if isinstance(exc, publisher.IncompleteLog):
                require(exc.observation, {"resolved": None, **{k: gap[k] for k in ("test_exit", "executed", "parsed")}})
            elif "invalid_lines" not in gap:
                raise
            require(sha256(log.read_bytes()), bindings["log_sha256"])
            return {
                "submitted": True,
                "patch_sha256": sha256(patch),
                "edited_files": len(edited),
                "native": None,
                "reason": "incomplete_grader_record",
                "partial": gap,
            }, {}
        if statuses.keys() != set(self.spec.FAIL_TO_PASS + self.spec.PASS_TO_PASS):
            raise ValueError("Unexpected case inventory")
        require(sha256(log.read_bytes()), bindings["log_sha256"])
        if capture is None:
            require(read(folder / "submission.json"), {"observed": observed, **bindings})
        result = {"submitted": True, "patch_sha256": sha256(patch), "edited_files": len(edited), "native": observed}
        groups = {
            "fix_cases": dict(Counter(statuses[name] for name in self.spec.FAIL_TO_PASS)),
            "preservation_cases": dict(Counter(statuses[name] for name in self.spec.PASS_TO_PASS)),
        }
        return result, groups

    def controls(self, folder: Path, issue: str) -> dict[str, Any]:
        pinned(folder / "base/sources.tar.gz", self.case["source_sha256"])
        logs = {k: checked_path(folder / "publisher" / (k + ".log")) for k in ("unchanged", "reference")}
        reproduced = publisher.compare_controls(self.spec, logs, self.reference, self.case["inputs"])
        require(reproduced, self.case["observed"])
        shown = select(issue, self.files)
        control = repair.unchanged_edit(self.files, shown)
        editor, _ = self.submission(folder / "editor", "control", control, shown)
        if editor["edited_files"] != 2 or editor["native"] != reproduced["unchanged"]:
            raise ValueError("Changed editor control")
        return {"publisher": reproduced, "editor": editor}


def same_steps(texts: list[str], answers: list[bytes], finals: list[bytes]) -> dict[str, bool]:
    """Equality only. No private message, patch or answer text enters the public comparison."""
    return {
        "lookup_reply": answers[0] == answers[3],
        "draft_request": texts[1] == texts[4],
        "draft_reply": answers[1] == answers[4],
        "review_request": texts[2] == texts[5],
        "review_reply": answers[2] == answers[5],
        "submission": finals[0] == finals[1],
    }


def captures(folder: Path, expected: dict[str, Any], audit: dict[str, Any], *, captured: bool) -> dict[str, Any]:
    """Require the selected layout and both conditions. Never infer a different format after a read failure."""
    path = folder / "capture.json"
    if not captured:
        if path.exists():
            raise ValueError("Unexpected capture")
        return dict.fromkeys(ARMS)
    if any((folder / f"{stem}.json").exists() for stem in ("result", *ARMS)):
        raise ValueError("Unexpected aggregate grade")
    record = read(path)
    executions = record.pop("executions")
    require(record, {**expected, "isolation": audit})
    if (
        not isinstance(executions, dict)
        or set(executions) != set(ARMS)
        or not all(isinstance(value, dict) for value in executions.values())
    ):
        raise ValueError("Incomplete execution records")
    return executions


def issue_record(
    run: Path,
    controls: Path,
    grades: tuple[Path, Path],
    case: dict[str, Any],
    trial: lookup.study.Study,
    digest: str,
    parquet: Path,
    *,
    captured: bool = False,
) -> dict[str, Any]:
    plan = trial.plan
    key = plan["task"]
    answers, texts, audit = checks.replay(run, trial, digest)
    lookup.check_delivery(trial, texts, answers)
    spec, reference = publisher.load_task(parquet, key, case["inputs"])
    native = Native(spec, case, trial.task.files, reference)
    expected = {
        "task": key,
        "scope": plan["scope"],
        "plan_sha256": digest,
        "controls": native.controls(controls, trial.task.issue),
    }
    require(read(controls / "result.json"), expected)
    verify_jobs(controls, set())
    first, second = (captures(folder, expected, audit, captured=captured) for folder in grades)
    results: dict[str, Any] = {}
    finals = []
    for i in (0, 3):
        arm = plan["schedule"][i]["condition"]
        reply, shown, info = trial.task.submission(arm, answers[i : i + 3])
        finals.append(reply)
        actual, groups = native.submission(grades[0] / arm, "Muse", reply, shown, capture=first[arm])
        repeated, details = native.submission(grades[1] / arm, "Muse", reply, shown, capture=second[arm])
        require(repeated, actual)
        require(details, groups)
        results[arm] = {**info, **actual, **groups}
    submitted = {arm for arm, result in results.items() if result["submitted"]}
    raw = {
        arm: {k: v for k, v in result.items() if k not in ("fix_cases", "preservation_cases")}
        for arm, result in results.items()
    }
    for arm in submitted:
        if (grades[0] / arm / "submission.log").samefile(grades[1] / arm / "submission.log"):
            raise ValueError("Reused submission log")
    # The frozen controller stops on a parser error. Only its prefix can have aggregate result files.
    for grade in grades:
        require(native.controls(grade, trial.task.issue), expected["controls"])
        verify_jobs(grade, submitted)
        if captured:
            continue
        stopped = False
        for arm, outcome in raw.items():
            path = grade / (arm + ".json")
            stopped |= "partial" in outcome
            if not stopped:
                require(read(path), outcome)
            elif path.exists():
                raise ValueError("Unexpected result after incomplete log")
        if not stopped:
            require(read(grade / "result.json"), {**expected, "isolation": audit, "results": raw})
        elif (grade / "result.json").exists():
            raise ValueError("Unexpected complete grade")
    return {
        "plan_sha256": digest,
        "first": plan["schedule"][0]["condition"],
        **audit,
        "same": same_steps(texts, answers, finals),
        "results": results,
    }


def collect(
    protocol_digest: str,
    *,
    sessions: Path,
    controls: Path,
    grades: Path,
    repeat: Path,
    package: Path,
    installed: Path,
    parquet: Path,
    model_file: Path,
    captured: bool = False,
) -> dict[str, Any]:
    """Reread evidence without submitting model requests, executing patches or starting containers."""
    protocol, assignments, cases = lookup.cohort(protocol_digest)
    library = lookup.Library.verify(package, installed, protocol["package_manifest_sha256"])
    model = read_model(model_file)
    issues = {}
    runs = []
    routes = []
    for key, digest in protocol["plans"].items():
        run = checked_path(sessions / key)
        freeze = checked_path(controls / key)
        folders = checked_path(grades / key), checked_path(repeat / key)
        records = [directory / "publisher/reference.log" for directory in (freeze, *folders)]
        if any(path.samefile(other) for i, path in enumerate(records) for other in records[:i]):
            raise ValueError("Reused grading output")
        trial = lookup.build(
            key, cases[key], assignments[key]["first"], library, parquet, freeze / "base/sources.tar.gz", model
        )
        routes.append({"route": trial.plan["route"], "offers": trial.plan["offers"]})
        require(routes[-1], routes[0])
        row = issue_record(run, freeze, folders, cases[key], trial, digest, parquet, captured=captured)
        runs.append((run, len(trial.plan["schedule"]), row["records_sha256"]))
        issues[key] = row
    checks.verify_sequence(runs)
    return {**routes[0], "issues": issues}
