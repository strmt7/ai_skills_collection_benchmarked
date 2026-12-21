"""Audit matched TestGenEval guidance studies without a model or publisher checkout."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any

from _trial_transcript import strict_json

ARMS = ("B0", "BK", "BC", "BR")
FRAME = ("pvlib", "pydicom", "astroid", "pyvista")
ROOT = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-14"
STUDIES = ("testgeneval-property-guidance-revision", "testgeneval-contract-guidance")
Record = dict[str, Any]


def digest(raw: bytes) -> str:
    """Return the SHA-256 identifier of exact artifact bytes."""
    return hashlib.sha256(raw).hexdigest()


def require(condition: bool, message: str) -> None:
    """Reject a broken evidence invariant, including under optimized Python."""
    if not condition:
        raise ValueError(message)


def decode(raw: bytes) -> Record:
    """Decode a study object with duplicate keys and nonstandard numbers prohibited."""
    value = strict_json(raw)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def same(actual: Any, expected: Any, field: str) -> None:
    """Compare typed JSON values and report the inconsistent field."""
    # Native booleans and numeric counts must remain distinct.
    if json.dumps(actual, sort_keys=True, allow_nan=False) != json.dumps(expected, sort_keys=True, allow_nan=False):
        raise ValueError(f"Inconsistent {field}")


def paired(candidate: list[bool | None], reference: list[bool | None]) -> Record:
    """Count trial pairs in matching task order. Missing grades never count as losses."""
    counts = dict.fromkeys(("matched", "missing", "candidate_wins", "candidate_losses", "both_pass", "both_fail"), 0)
    for left, right in zip(candidate, reference, strict=True):
        if left is None or right is None:
            counts["missing"] += 1
            continue
        counts["matched"] += 1
        if left == right:
            counts["both_pass" if left else "both_fail"] += 1
        else:
            counts["candidate_wins" if left else "candidate_losses"] += 1
    return counts


def summarize(blocks: list[Record]) -> Record:
    """Rebuild the registered decision and per-condition totals from the complete schedule."""
    verdicts: dict[str, list[bool | None]] = {}
    counts: Record = {}
    for arm in ARMS:
        rows = [block["attempts"][arm] for block in blocks]
        values = [None if row["native"] is None else row["native"]["unfiltered_tests_passed"] for row in rows]
        require(all(v is None or type(v) is bool for v in values), f"Invalid acceptance for {arm}")
        verdicts[arm] = values
        metrics = [row["model"]["metrics"] for row in rows if row["model"] and row["model"]["status"] == "completed"]
        counts[arm] = {
            "scheduled": len(rows),
            "unfiltered_pass": values.count(True),
            "unfiltered_fail": values.count(False),
            "native_missing": values.count(None),
            "responses_with_token_measurement": len(metrics),
            "total_prompt_tokens": sum(m["prompt_tokens"] for m in metrics),
            "total_generated_tokens": sum(m["generated_tokens"] for m in metrics),
            "budget_finishes": sum(m["finish_reason"] == "length" for m in metrics),
        }
    comparisons = {arm: paired(verdicts["BR"], verdicts[arm]) for arm in ARMS[:-1]}
    complete = bool(blocks) and all(c["native_missing"] == 0 for c in counts.values())
    advance = complete and all(
        comparisons[arm]["candidate_wins"] > 0 and comparisons[arm]["candidate_losses"] == 0 for arm in ("B0", "BK")
    )
    return {
        "registered_attempts": len(blocks) * len(ARMS),
        "counts": counts,
        "paired_unfiltered_outcomes": comparisons,
        "all_native_measurements_available": complete,
        "candidate_met_scope_advancement_rule": advance,
    }


def evidence(artifact: Path, manifest: Record) -> dict[str, bytes]:
    """Read bounded response and grader records only after checking the exact roster."""
    hashes = manifest["member_sha256"]
    with zipfile.ZipFile(artifact / "native-evidence.zip") as archive:
        entries = archive.infolist()
        require(len(entries) <= 32 and sum(e.file_size for e in entries) <= 16 * 1024**2, "Evidence exceeds limits")
        same(sorted(e.filename for e in entries), sorted(hashes), "archive roster")
        output = {}
        for entry in entries:
            require(entry.file_size <= 2 * 1024**2, "Oversized observation")
            data = archive.read(entry)
            same(digest(data), hashes[entry.filename], entry.filename)
            output[entry.filename] = data
    return output


def frozen_requests(artifact: Path, manifest: Record, directory: str, project: str) -> dict[str, bytes]:
    """Rebuild both skill interventions from the archived requests for one project."""
    prior = manifest["preceding_request_archives"][directory]
    study = f"testgeneval-{project}-budget-study"
    same(prior["study_directory"], study, "preceding study")
    original_study = artifact.parent / study
    source = decode((original_study / "observations.json").read_bytes())
    same(source["frame_sha256"], manifest["original_frame_sha256"], "development frame")
    same(source["model"], manifest["model"], "provider configuration")
    same(source["publisher_revision"], manifest["publisher_revision"], "publisher revision")
    path = original_study / "evidence.zip"
    require(path.stat().st_size <= 2 * 1024**2, "Oversized reference archive")
    same(digest(path.read_bytes()), prior["archive_sha256"], study)
    with zipfile.ZipFile(path) as archive:
        requests = {}
        for arm in ARMS[:-1]:
            name = f"budget-4096/{arm}/request.json"
            (member,) = [item for item in archive.infolist() if item.filename == name]
            require(member.file_size <= 2 * 1024**2, "Oversized reference request")
            requests[arm] = archive.read(member)
            same(digest(requests[arm]), source["evidence_member_sha256"][name], "preceding request")
            (slot,) = [
                row
                for row in source["slots"]
                if row["condition"] == arm and row["max_generated_tokens"] == 4096 and project in row["task"]
            ]
            same(slot["task"], manifest["case_bindings"][FRAME.index(project)]["task"], "registered task")
            same(slot["seed"], decode(requests[arm])["options"]["seed"], "registered seed")
    template = decode(requests["BC"])
    content = template["messages"][0]["content"].encode()
    original = (artifact.parent / STUDIES[0] / "maintained-skill.md").read_bytes()
    same(digest(original), "3d07afa98b55326f6c99203fe7f4bbe2814183f1cb2adc71213ecb96fb637370", "original skill")
    require(content.endswith(original), "Original skill missing from request")
    for arm, kind in (("BC", "maintained"), ("BR", "experimental")):
        skill = (artifact / f"{kind}-skill.md").read_bytes()
        field = "maintained_skill_sha256" if arm == "BC" else "revised_skill_sha256"
        same(digest(skill), manifest[field], field)
        if arm == "BC" and skill == original:
            continue
        template["messages"][0]["content"] = (content.removesuffix(original) + skill).decode()
        requests[arm] = (json.dumps(template, ensure_ascii=False, indent=2) + "\n").encode()
    return requests


def inspect_prediction(content: str, expected_digest: str) -> Record:
    """Check the publisher's first full-generation code block without executing it."""
    # The pinned InstructPrompt accepts a missing closing fence, including clipped replies.
    parts = content.replace("```python", "```").split("```", 2)
    prediction = parts[1] if len(parts) > 1 else "compilation error"
    same(digest(prediction.encode()), expected_digest, "prediction digest")
    require(len(prediction) <= 128 * 1024, "Oversized prediction")
    result: Record = {
        "prediction_sha256": expected_digest,
        "closed_fence": len(parts) == 3,
        "file_compiles": False,
        "syntax_error_line": None,
        "intact_file_execution": None,
    }
    try:
        # Use the submitted source's own future flags. Never import or execute the result.
        compile(prediction, "<prediction>", "exec", dont_inherit=True)
    except SyntaxError as exc:
        result["syntax_error_line"] = exc.lineno
    else:
        result["file_compiles"] = True
    return result


def _sessions(text: str) -> list[str]:
    """Split only pytest session banners in the two frozen full-generation studies."""
    return re.split(r"(?m)^=+ test session starts =+\r?$", text)[1:]


def _session(session: str) -> tuple[int, list[str]]:
    """Read the recorded pytest exit and summary, ignoring subsequent coverage commands."""
    log, separator, tail = session.partition(" Return Code: ")
    require(bool(separator and tail.strip()), "Missing pytest exit")
    code = int(tail.split()[0])
    _, summary = re.split(r"(?m)^=+ short test summary info =+\r?$", log)
    outcomes = re.findall(r"(?m)^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) ", summary)
    require(bool(outcomes), "Missing pytest results")
    if code in (0, 1):
        collected = re.findall(r"(?m)^collected (\d+) items?\r?$", log)
        same(collected, [str(len(outcomes))], "pytest collection count")
        require(
            set(outcomes) <= {"PASSED", "FAILED"} and (code == 1) == ("FAILED" in outcomes), "Inconsistent pytest exit"
        )
    elif code == 2:
        require("collected 0 items / 1 error" in log and outcomes == ["ERROR"], "Expected collection error")
    else:
        raise ValueError("Unexpected pytest exit")
    return code, outcomes


def inspect_sessions(raw: bytes, native: Record) -> Record:
    """Reconcile isolated invocations and the rebuilt pytest suite for the archived studies."""
    before, after = raw.decode().split(">>>>> Tests config")
    require(after.startswith("full pred\n"), "Expected one full prediction")
    require(
        after.count(">>>>> All Tests Passed") + after.count(">>>>> Some Tests Failed") == 1,
        "Missing or conflicting filtered verdict",
    )
    isolated = _sessions(before)
    commands = re.findall(r"(?m)^.*? Command: [^\n]*?coverage run -m pytest ", before)
    same(len(isolated), len(commands), "isolated invocation count")
    require(bool(isolated), "Missing isolated pytest sessions")
    # These studies have exactly one item or one collection error per isolated run.
    statuses = {0: "PASSED", 1: "FAILED", 2: "ERROR"}
    totals = dict.fromkeys(statuses.values(), 0)
    for session in isolated:
        code, results = _session(session)
        require(results == [statuses[code]], "Inconsistent isolated pytest outcome")
        totals[statuses[code]] += 1
    rebuilt = _sessions(after)
    same(len(rebuilt), int(totals["PASSED"] > 0), "rebuilt suite count")
    items = None
    if rebuilt:
        code, results = _session(rebuilt[0])
        same(code == 0, native["tests_passed"], "rebuilt pytest exit")
        items = 0 if code == 2 else len(results)
    else:
        same(native["tests_passed"], False, "empty filtered result")
    all_passed = native["tests_passed"] and totals["PASSED"] == len(isolated)
    same(all_passed, native["unfiltered_tests_passed"], "isolated verdict")
    return {
        "isolated_passed": totals["PASSED"],
        "isolated_failed": totals["FAILED"],
        "isolated_errors": totals["ERROR"],
        "rebuilt_items": items,
    }


def check_log(raw: bytes, native: Record, summary: Record) -> None:
    """Check primary publisher markers and preserve missing coverage separately from zero."""
    # Each archived grade contains one full-generation configuration.
    _, config = raw.decode().split(">>>>> Tests config")
    same(config.split()[0], "full", "grading mode")
    markers = [line.split(">>>>> ", 1)[1].strip() for line in config.splitlines() if ">>>>> " in line]
    filtered = [s for s in markers if s in {"All Tests Passed", "Some Tests Failed"}]
    original = [s for s in markers if s in {"Unfiltered Tests Passed", "Unfiltered Tests Failed"}]
    require(len(original) == 1 and len(filtered) <= 1, "Missing or conflicting publisher verdict")
    passed = filtered == ["All Tests Passed"]
    accepted = original == ["Unfiltered Tests Passed"]
    same(native["tests_passed"], passed, "filtered verdict")
    same(native["unfiltered_tests_passed"], accepted, "unfiltered verdict")
    # The publisher derives this flag from either verdict marker, without compiling the file.
    same(native["unfiltered_tests_compiled"], bool(original), "publisher compilation flag")
    same(summary["full_unfiltered_pass_at_1"], accepted, "acceptance")
    coverage = float(config.split("CoverageLOG: ")[1].split("%")[0]) if passed and "CoverageLOG" in config else -1
    same(native["coverage"], coverage, "logged coverage")
    # get_eval_report gives zero for an empty set of nonnegative measurements.
    same(summary["full_av_coverage"], coverage if coverage >= 0 else 0, "coverage summary")
    same([native[k] for k in ("mutation_num", "mutation_score")], [-1, -1], "mutation lane")


def check_attempt(
    row: Record, prefix: str, request: bytes, data: dict[str, bytes], arm: str
) -> tuple[set[str], Record | None]:
    """Verify one attempt against its request. Return consumed evidence and separate file diagnostics."""
    same(row["condition"], arm, "condition")
    same(digest(request), row["request_sha256"], f"{prefix} request")
    used: set[str] = set()
    model = row["model"]
    native = row["native"]
    same(row["status"] == "native-measurement", native is not None, "native status")
    if not model or model["status"] != "completed":
        require(native is None, "Missing response for graded prediction")
        return used, None
    same(model["condition"], arm, "response condition")
    response_path = f"{prefix}/response.json"
    raw = data[response_path]
    used.add(response_path)
    response = decode(raw)
    same(digest(raw), model["response_sha256"], f"{prefix} response")
    planned = decode(request)
    same(response["model"], planned["model"], "model")
    same(response["done"], True, "completion")
    same(response["prompt_eval_count"], row["expected_prompt_tokens"], "prompt tokens")
    require(type(response["eval_count"]) is int and type(response["prompt_eval_count"]) is int, "Invalid token counts")
    require(0 < response["eval_count"] <= planned["options"]["num_predict"], "Invalid generation length")
    expected = {
        "requested_model": planned["model"],
        "resolved_model": response["model"],
        "finish_reason": response["done_reason"],
        "prompt_tokens": response["prompt_eval_count"],
        "generated_tokens": response["eval_count"],
        **{key: response[key] for key in ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration")},
    }
    same(model["metrics"], expected, f"{prefix} provider metrics")
    result = inspect_prediction(response["message"]["content"], model["prediction_sha256"])
    if native is not None:
        log = f"{prefix}/publisher.eval.log"
        same(digest(data[log]), row["logs_sha256"], f"{prefix} log")
        used.add(log)
        check_log(data[log], native, row["publisher_summary"])
        result.update(inspect_sessions(data[log], native))
        result.update(rebuilt_pass=native["tests_passed"], unfiltered_pass=native["unfiltered_tests_passed"])
    return used, result


def check_study(artifact: Path) -> Record:
    """Audit one registered four-condition study from its archived files.

    Parameters
    ----------
    artifact : Path
        Study directory alongside its historical budget comparisons.

    Returns
    -------
    dict
        Recomputed paired outcomes, costs and development decision.

    Raises
    ------
    ValueError
        If native evidence, matched inputs or reported outcomes disagree.
    """
    manifest = decode((artifact / "manifest.json").read_bytes())
    raw = (artifact / "observations.json").read_bytes()
    same(digest(raw), manifest["observations_sha256"], "observations")
    results = decode(raw)
    same(results["registration_sha256"], manifest["study_registration_sha256"], "registration")
    same(manifest["initial_eligible_attempts"], len(ARMS) * len(FRAME), "frame size")
    data = evidence(artifact, manifest)
    used: set[str] = set()
    diagnostics: Record = {}
    blocks = results["blocks"]
    for index, (project, block, binding) in enumerate(zip(FRAME, blocks, manifest["case_bindings"], strict=True)):
        directory = f"case-{index + 1}"
        task = block["task"]
        same([block["directory"], task], [directory, binding["task"]], "task binding")
        same(binding["directory"], directory, "case directory")
        same(sorted(block["attempts"]), sorted(ARMS), "attempt roster")
        same(block["order"], binding["serial_order"], "serial order")
        same(block["order"], [ARMS[(n + index) % 4] for n in (0, 1, 3, 2)], "balanced order")
        requests = frozen_requests(artifact, manifest, directory, project)
        reference = decode(requests["B0"])
        same(reference["options"]["num_predict"], 4096, "output budget")
        same(reference["model"], manifest["model"]["name"], "model name")
        same(reference["options"]["num_ctx"], binding["context_tokens"], "context limit")
        for arm, request in requests.items():
            row = block["attempts"][arm]
            same(row["task"], task, "attempt task")
            value = decode(request)
            value["messages"][0]["content"] = reference["messages"][0]["content"]
            same(value, reference, "matched inputs")
            prefix = f"{directory}/{arm}"
            members, diagnostics[prefix] = check_attempt(row, prefix, request, data, arm)
            used.update(members)
    same(sorted(used), sorted(data), "unclaimed evidence")
    summary = summarize(blocks)
    for field, expected in summary.items():
        same(results[field], expected, field)
    return {"study": artifact.name, **summary, "diagnostics": diagnostics}


def build_parser() -> argparse.ArgumentParser:
    """Build the offline comparison checker.

    Returns
    -------
    argparse.ArgumentParser
        Parser for read-only validation and JSON reporting.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True, help="Verify every recorded comparison")
    parser.add_argument("--json", action="store_true", help="Print machine-readable results")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Verify each archived comparison independently and collect errors.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments. Use the process arguments when omitted.

    Returns
    -------
    int
        Zero when all checks pass, otherwise one.
    """
    args = build_parser().parse_args(argv)
    errors = []
    summaries = []
    for name in STUDIES:
        try:
            summaries.append(check_study(ROOT / name))
        except (
            OSError,
            KeyError,
            TypeError,
            IndexError,
            ValueError,
            AttributeError,
            RecursionError,
            zipfile.BadZipFile,
        ) as exc:
            errors.append(f"{name}: {exc}")
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors, "studies": summaries}))
    else:
        for report in summaries:
            files = [r for r in report["diagnostics"].values() if r is not None]
            compiled = sum(r["file_compiles"] for r in files)
            print(
                f"{report['study']} verified {report['registered_attempts']} scheduled attempts. "
                f"{compiled}/{len(files)} extracted files compile. Intact execution unmeasured."
            )
        for message in errors:
            print(message)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
