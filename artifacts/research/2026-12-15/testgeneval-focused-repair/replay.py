"""Verify the frozen, paired test-repair study offline without running submissions."""

from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import controls
import method
import validate_intact_test_runs as intact
import validate_testgeneval_guidance as history
from _trial_transcript import strict_json
from validate_testgeneval_guidance import decode, digest, require, same

HERE = Path(__file__).resolve().parent
REGISTRATION = "8f5e150dd504197c032a4c5ba2cbe871307f7897d0a00a877d62afd064bd72b1"
ARCHIVE = "ee005070dd843b2e7cf9ae2bc9a692302c7986d245f00c598e6feeba007ed7a6"
COMPLETION = "865e663cf6accae05911d336be10bb6817df6b06e98e6afac591df54a8067fbd"
CONTROLS = {
    "ok": "clean",
    "mixed": "failed",
    "broken": "collection_error",
    "empty": "empty",
    "only-skip": "no_passes",
    "setup-error": "failed",
    "witness": "clean",
    "mut-witness": "failed",
    "mut-ok": "clean",
}


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def bound(name, expected):
    raw = (HERE / name).read_bytes()
    same(digest(raw), expected, name)
    return raw


def submission(raw, request, slot, receipt, draft):
    """Match the provider transport, parser digest and original request before applying a change."""
    same(digest(canonical(request)), slot["request_sha256"], "message bytes")
    same(digest(raw), receipt["response_sha256"], "response bytes")
    same(
        [receipt["condition"], receipt["provider_http_status"], receipt["status"]],
        [slot["condition"], 200, "completed"],
        "measured slot",
    )
    reply = decode(raw)
    same([reply["model"], reply["done"], reply["message"]["role"]], [request["model"], True, "assistant"], "completion")
    require(not reply["message"].get("tool_calls") and not reply["message"].get("images"), "Unexpected tool or image")
    metrics = receipt["metrics"]
    same(
        metrics,
        {
            "requested_model": request["model"],
            "resolved_model": reply["model"],
            "finish_reason": reply["done_reason"],
            "prompt_tokens": reply["prompt_eval_count"],
            "generated_tokens": reply["eval_count"],
            **{k: reply[k] for k in ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration")},
        },
        "native metrics",
    )
    opts = request["options"]
    same(
        [slot["seed"], slot["expected_prompt_tokens"], slot["max_generated_tokens"]],
        [opts["seed"], reply["prompt_eval_count"], opts["num_predict"]],
        "request budget",
    )
    require(0 < metrics["prompt_tokens"] <= opts["num_ctx"] - 4096, "Input clipped")
    require(0 < metrics["generated_tokens"] <= opts["num_predict"] == 4096, "Output exceeds limit")
    require(0 < receipt["controller_elapsed_seconds"] <= 240, "Timeout")
    text = reply["message"]["content"]
    history.inspect_prediction(text, receipt["prediction_sha256"])
    try:
        return method.materialize(draft, digest(draft), text, slot["condition"][0]), None
    except ValueError as exc:
        return None, str(exc)


def verify_fault(source, fault):
    def blob(data):
        return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()

    same(blob(source), fault["source"], "original project blob")
    lines = source.splitlines(keepends=True)
    index = fault["line"] - 1
    original = fault["original"].encode()
    same(lines[index].count(original), 1, "fault location")
    lines[index] = lines[index].replace(original, fault["replacement"].encode())
    same(blob(b"".join(lines)), fault["mutant"], "injected project blob")


def verify_block(member, case, block, reg, task, image):
    """Check study admission, provider completion and image cleanup for a single project."""
    plan_raw = member("plan.json")
    plan = decode(plan_raw)
    receipt_raw = member("receipt.json")
    receipt = decode(receipt_raw)
    admission = member("admission.json")
    transport = member("collection.json")
    same(digest(admission), receipt["eligibility_sha256"], "trial admission")
    gate = decode(admission)
    same(
        [
            gate["admitted"],
            gate["study_registration_sha256"],
            gate["collection_controls_sha256"],
            gate["model_inferences_at_admission"],
            gate["reference_test_file_contents_requested"],
        ],
        [True, REGISTRATION, digest(transport), 0, False],
        "admission",
    )
    checks = decode(transport)
    same(
        [
            checks["passed"],
            checks["temporary_listener_after_cleanup"],
            len(checks["attempt_transport_controls"]),
            checks["controller_sha256"],
        ],
        [True, False, 9, case["controller_sha256"]],
        "transport controls",
    )
    same(
        [case["plan_sha256"], receipt["frozen_plan_sha256"], gate["trial_plan_sha256"]], [digest(plan_raw)] * 3, "plan"
    )
    cleanup = decode(member("cleanup.json"))
    same(cleanup["image"], image["reference"], "image ownership")
    require(
        cleanup["owned_reference_removed"] or cleanup["initial_ref_present"] or cleanup["initial_config_present"],
        "cleanup",
    )
    same(
        block,
        {
            "task": task["id"],
            "order": case["order"],
            "controller_completed": True,
            "provider_idle_after_block": True,
            "completed_responses": 6,
            "result_receipt_sha256": digest(receipt_raw),
        },
        "block",
    )
    same([plan["real_task"]["id"], case["task"]], [task["id"]] * 2, "task")
    same(plan["provider_model"], reg["provider_model"], "provider")
    same(gate["collection_revision"], plan["collection_base"], "source revision")
    same(gate["controller_sha256"], case["controller_sha256"], "controller identity")
    same(receipt["scheduled_attempts"], len(method.ARMS), "complete block")
    same(
        plan["limits"],
        {"request_timeout_seconds": 240, "decoded_response_bytes": 1048576, "allowed_tool_calls": 0},
        "limits",
    )
    return plan, receipt


def verify_controls(run, fault):
    """Require the clean witness and the unrelated control to respond differently to the mutation."""
    probes = {k: v.encode() for k, v in decode((intact.STUDY / "schedule.json").read_bytes())["controls"].items()}
    probes.update(
        {
            "only-skip": b'import pytest\n@pytest.mark.skip(reason="fixture")\ndef test_skipped(): assert False\n',
            "setup-error": b'import pytest\n@pytest.fixture\ndef blocked():raise RuntimeError("invalid fixture")\ndef test_one(blocked):pass\n',
            "mut-ok": probes["ok"],
            "witness": fault["witness"].encode(),
            "mut-witness": fault["witness"].encode(),
        }
    )
    observed = {k: run(k, v) for k, v in probes.items()}
    same({k: r["outcome"] for k, r in observed.items()}, CONTROLS, "testbed controls")
    same(method.detections(observed["ok"], observed["mut-ok"]), [], "negative control")
    same(
        method.detections(observed["witness"], observed["mut-witness"]), [observed["witness"]["items"][0][0]], "witness"
    )
    same(observed["mut-witness"]["failures"][0]["error"], "AssertionError", "fault effect")


def verify_project(i, case, block, reg, data, original, draft, diagnostics, candidate, fault):
    key = f"case-{i}"
    project = history.FRAME[i - 1]
    same([case["directory"], case["project"]], [key, project], "project")
    parent = history.ROOT / history.STUDIES[-1]
    source = history.frozen_requests(parent, decode((parent / "manifest.json").read_bytes()), key, project)
    with zipfile.ZipFile(history.ROOT / f"testgeneval-{project}-budget-study/evidence.zip") as z:
        task = decode(z.read("protocol/calibration-task.json"))
        fields = {k: task[k] for k in ("patch", "test_file", "code_file", "base_commit", "id")}
        project_bytes = z.read("protocol/working-source.json")
        image = decode(z.read("protocol/image-admission.json"))
    same(decode(project_bytes)["expected_after_publisher_apply"][task["code_file"]], fault["source"], "fault input")
    prompt = decode(source["B0"])["messages"][1]["content"]
    verify_fault(prompt.split("```python\n", 1)[1].rsplit("\n```\n\nThe code file", 1)[0].encode(), fault)
    with zipfile.ZipFile(intact.STUDY / "native.zip") as z:
        files = {
            "inside.py": (HERE / "inside.py").read_bytes(),
            "observer.py": z.read("observer.py"),
            "working-source.json": project_bytes,
        }

    def member(name):
        return data.pop(key + "/" + name)

    plan, receipt = verify_block(member, case, block, reg, task, image)
    same(plan["original_draft_sha256"], digest(draft), "starting draft")
    same(plan["revised_skill_sha256"], digest(candidate), "intervention")
    same(plan["feedback"], diagnostics, "original feedback")
    same(case["order"], [method.ARMS[(i - 1 + j) % 6] for j in (0, 1, 5, 2, 4, 3)], "rotated order")
    versions = set()

    def run(name, raw):
        inputs = {**fields, "draft_sha256": digest(raw)}
        if name.startswith("mut-"):
            inputs["fault"] = {k: v for k, v in fault.items() if k != "witness"}
        packet = intact._packet({**files, "draft.py": raw, "task.json": json.dumps(inputs, sort_keys=True).encode()})
        native = {leaf: member(name + "/" + leaf) for leaf in ("record.json", "stdout.native", "stderr.native")}
        out = intact._run(native, "", packet, inputs, image)
        method.roster(out)
        versions.add((out["python"], out["pytest"]))
        return out

    def paired(name, raw):
        ref = run(name, raw)
        hits = None
        if ref["outcome"] in ("clean", "failed"):
            hits = method.detections(ref, run("mut-" + name, raw))
        return ref, hits

    verify_controls(run, fault)
    baseline, base_hits = paired("draft", draft)
    for k in ("outcome", "events", "failures", "selected", "deselected", "exit_code", "omitted_failures"):
        same(baseline[k], original[k], "repeated draft " + k)
    rows = {}
    for arm, slot, attempt in zip(case["order"], plan["attempts"], receipt["results"], strict=True):
        same([slot["task"], slot["condition"]], [task["id"], arm], "assignment")
        request = decode(source[{"0": "B0", "K": "BK", "R": "BC"}[arm[1]]])
        if arm[1] == "R":
            prior = (parent / "maintained-skill.md").read_text(encoding="utf-8")
            system = request["messages"][0]["content"]
            require(system.endswith(prior), "Wrong instruction source")
            request["messages"][0]["content"] = system.removesuffix(prior) + candidate.decode()
        request["messages"][1]["content"] = method.user_message(prompt, draft, diagnostics, arm[0])
        raw, reason = submission(member(arm + "/response.json"), request, slot, attempt, draft)
        result = {"outcome": "invalid", "reason": reason, "recovered": False, **attempt["metrics"]}
        if raw is not None:
            ref, hits = paired(arm, raw)
            result.update(method.compare(baseline, ref))
            result.update(
                outcome=ref["outcome"],
                events=ref["events"],
                unchanged=raw == draft,
                prediction_sha256=digest(raw),
                detected=hits,
                lost_detections=None if hits is None or base_hits is None else len(set(base_hits) - set(hits)),
            )
        rows[arm] = result
    same(len(versions), 1, "testbed versions")
    return {"project": project, "draft": baseline["outcome"], "initial_detections": base_hits, "attempts": rows}


def summarize(projects):
    counts = {}
    for arm in method.ARMS:
        rows = [p["attempts"][arm] for p in projects]
        measured = [r for r in rows if r.get("detected") is not None]
        counts[arm] = {
            "scheduled": len(rows),
            "recovered": sum(r["recovered"] for r in rows),
            "call_recoveries": sum(
                r["recovered"] for p, r in zip(projects, rows, strict=True) if p["draft"] == "failed"
            ),
            "outcomes": dict(Counter(r["outcome"] for r in rows)),
            "unchanged": sum(r.get("unchanged", False) for r in rows),
            "clipped": sum(r["finish_reason"] == "length" for r in rows),
            "detected": sum(bool(r["detected"]) for r in measured),
            "paired_executions": len(measured),
            "with_passing_reference": sum(r["events"].get("call.passed", 0) > 0 for r in measured),
            "lost_passes": sum(r.get("lost_passes", 0) for r in rows),
            "input_tokens": sum(r["prompt_tokens"] for r in rows),
            "output_tokens": sum(r["generated_tokens"] for r in rows),
            "duration_ns": sum(r["total_duration"] for r in rows),
        }

    def scores(arm):
        return [p["attempts"][arm]["recovered"] for p in projects]

    contrasts = [("E" + g, "F" + g) for g in "0KR"] + [(m + "R", m + g) for m in "FE" for g in "0K"]
    return {
        "by_condition": counts,
        "paired": {a + " vs " + b: history.paired(scores(a), scores(b)) for a, b in contrasts},
    }


def replay():
    reg = decode(bound("study-registration.json", REGISTRATION))
    for k, path in [
        ("method", "method.py"),
        ("controls", "controls.py"),
        ("runner", "inside.py"),
        ("protocol", "protocol.md"),
    ]:
        bound(path, reg[k + "_sha256"])
    same(controls.check(), 45, "protocol controls")
    candidate = bound("candidate.md", reg["candidate_sha256"])
    faults = strict_json(bound("faults.json", reg["faults_sha256"]))
    completion = decode(bound("completion.json", COMPLETION))
    same(
        [
            reg["attempts"],
            reg["model_inferences_at_registration"],
            completion["study_registration_sha256"],
            completion["scheduled_attempts"],
        ],
        [24, 0, REGISTRATION, 24],
        "registration",
    )
    bound("trial.zip", ARCHIVE)
    with zipfile.ZipFile(HERE / "trial.zip") as archive:
        require(sum(x.file_size for x in archive.infolist()) <= 8 * 1024**2, "Oversize archive")
        data = {k: archive.read(k) for k in archive.namelist()}
        same(len(data), len(archive.namelist()), "duplicate member")
    initial = intact.verify()
    previous = history.check_study(history.ROOT / history.STUDIES[-1])
    drafts = intact._drafts(decode((intact.STUDY / "schedule.json").read_bytes())["schedule"])
    projects = []
    for i, (case, block, fault) in enumerate(zip(reg["cases"], completion["blocks"], faults, strict=True), 1):
        key = "case-" + str(i)
        original = initial["attempts"][key + "/s2-b0"]
        feedback = {
            k: original[k] for k in ("exit_code", "selected", "deselected", "events", "failures", "omitted_failures")
        }
        feedback["compile_error_line"] = previous["diagnostics"][key + "/B0"]["syntax_error_line"]
        projects.append(
            verify_project(i, case, block, reg, data, original, drafts[i, "s2-b0"], feedback, candidate, fault)
        )
    same(len(projects), 4, "project count")
    same(list(data), [], "unclaimed observations")
    return {"summary": summarize(projects), "projects": projects}


if __name__ == "__main__":
    report = replay()
    same(report, decode((HERE / "observations.json").read_bytes()), "published comparison")
    print(json.dumps(report["summary"], indent=2))
