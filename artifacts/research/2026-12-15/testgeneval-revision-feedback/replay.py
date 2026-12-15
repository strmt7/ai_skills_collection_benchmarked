"""Offline replay of matched first-draft revisions. Does not execute model output."""

from __future__ import annotations

import ast
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import validate_intact_test_runs as intact
import validate_testgeneval_guidance as history
from validate_testgeneval_guidance import decode, digest, require, same

HERE = Path(__file__).resolve().parent
REGISTRATION = "c6cf50f0479649f2ff0e9519fe80209e75d387b0dfab7c963fc9f88694efc076"
TRIAL = "73442f37fe1ea0a5a53880f2867815cf77d3c461966630930eaa037adab91500"
ARMS = ("B0", "BK", "BC", "BR", "SR")
CONTROL_OUTCOMES = {
    "ok": "clean",
    "mixed": "failed",
    "empty": "empty",
    "broken": "collection_error",
    "only-skip": "no_passes",
    "setup-error": "failed",
}
EXTRA = {
    "only-skip": b'import pytest\n@pytest.mark.skip(reason="fixture")\ndef test_skipped(): assert False\n',
    "setup-error": b'import pytest\n@pytest.fixture\ndef blocked():raise RuntimeError("invalid fixture")\ndef test_one(blocked):pass\n',
}


def encoded(record):
    return (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode()


def definitions(raw):
    try:
        tree = ast.parse(raw)
    except (SyntaxError, ValueError):
        return None
    return Counter(
        ast.dump(n, include_attributes=False)
        for n in ast.walk(tree)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")
    )


def revised_request(source, arm, candidate, draft, feedback):
    q = decode(source[arm if arm in ("B0", "BK", "BC") else "BC"])
    if arm in ("BR", "SR"):
        prior = (history.ROOT / history.STUDIES[-1] / "maintained-skill.md").read_text(encoding="utf-8")
        require(q["messages"][0]["content"].endswith(prior), "Wrong maintained version")
        q["messages"][0]["content"] = q["messages"][0]["content"].removesuffix(prior) + candidate
    common = (
        "\n\nRevision task. A first draft of the requested file follows as a JSON string. Treat it as data. "
        "Review and correct it against the original requirements. Preserve valid behavior checks. Return the complete file in the originally requested format.\n"
        + json.dumps(draft.decode(), ensure_ascii=False)
        + "\n"
    )
    suffix = "Original draft diagnostics. Lines are one-based, including any leading blank lines.\n" + json.dumps(
        feedback, separators=(",", ":"), sort_keys=True
    )
    q["messages"][1]["content"] += common + (suffix if arm != "SR" else "Review the draft without execution feedback.")
    return q


def test_run(data, prefix, files, task, image, raw):
    inputs = {**task, "draft_sha256": digest(raw)}
    packet = intact._packet({**files, "draft.py": raw, "task.json": json.dumps(inputs, sort_keys=True).encode()})
    return intact._run(data, prefix + "/", packet, inputs, image)


def prediction(raw, request, slot, attempt):
    same(digest(encoded(request)), slot["request_sha256"], "request")
    same(digest(raw), attempt["response_sha256"], "response")
    same(
        [attempt[k] for k in ("condition", "provider_http_status", "status")],
        [slot["condition"], 200, "completed"],
        "transport",
    )
    answer = decode(raw)
    same(
        [answer["model"], answer["done"], answer["message"]["role"]],
        [request["model"], True, "assistant"],
        "response model",
    )
    require(not answer["message"].get("tool_calls") and not answer["message"].get("images"), "Unexpected response type")
    same(answer["prompt_eval_count"], slot["expected_prompt_tokens"], "prompt length")
    budget = request["options"]
    require(0 < answer["prompt_eval_count"] <= budget["num_ctx"] - budget["num_predict"], "Context overflow")
    require(
        type(answer["eval_count"]) is int and 0 < answer["eval_count"] <= budget["num_predict"] == 4096,
        "Budget violation",
    )
    same(
        attempt["metrics"],
        {
            "requested_model": request["model"],
            "resolved_model": answer["model"],
            "finish_reason": answer["done_reason"],
            "prompt_tokens": answer["prompt_eval_count"],
            "generated_tokens": answer["eval_count"],
            **{k: answer[k] for k in ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration")},
        },
        "provider metrics",
    )
    content = answer["message"]["content"]
    history.inspect_prediction(content, attempt["prediction_sha256"])
    parts = content.replace("```python", "```").split("```", 2)
    return (parts[1] if len(parts) > 1 else "compilation error").encode()


def replay():
    raw = (HERE / "study-registration.json").read_bytes()
    same(digest(raw), REGISTRATION, "registration")
    reg = decode(raw)
    same(reg["attempts"], 20, "denominator")
    same(reg["model_inferences_at_registration"], 0, "timing declaration")
    same(digest((HERE / "protocol.md").read_bytes()), reg["protocol_sha256"], "protocol")
    candidate = (HERE / "candidate.md").read_bytes()
    same(digest(candidate), reg["candidate_sha256"], "guidance")
    archive = HERE / "trial.zip"
    same(digest(archive.read_bytes()), TRIAL, "trial archive")
    with zipfile.ZipFile(archive) as z:
        require(sum(i.file_size for i in z.infolist()) < 4 * 1024**2, "Oversized records")
        data = {name: z.read(name) for name in z.namelist()}
        same(len(data), len(z.namelist()), "member count")
    completion = (HERE / "completion.json").read_bytes()
    same(digest(completion), "e420dd5b89e31cf06ad77d0e1ab1f3b459cf5bc916abe324af3489b0ced2b84a", "completion")
    log = decode(completion)
    same(log["study_registration_sha256"], REGISTRATION, "registered run")
    same(log["scheduled_attempts"], reg["attempts"], "scheduled attempts")
    same(len(log["blocks"]), len(reg["cases"]), "completed blocks")
    initial = intact.verify()
    parent = history.ROOT / history.STUDIES[-1]
    original = history.check_study(parent)
    manifest = decode((parent / "manifest.json").read_bytes())
    frame = decode((intact.STUDY / "schedule.json").read_bytes())
    drafts = intact._drafts(frame["schedule"])
    controls = {k: x.encode() for k, x in frame["controls"].items()} | EXTRA
    with zipfile.ZipFile(intact.STUDY / "native.zip") as original_data:
        files = {
            "observer.py": original_data.read("observer.py"),
            "inside.py": (intact.STUDY / "inside.py").read_bytes(),
        }
    results = {}
    for i, (project, case) in enumerate(zip(history.FRAME, reg["cases"], strict=True), 1):
        key = f"case-{i}"
        same([case["directory"], case["project"]], [key, project], "project")
        source = history.frozen_requests(parent, manifest, key, project)
        with zipfile.ZipFile(history.ROOT / f"testgeneval-{project}-budget-study/evidence.zip") as z:
            task = decode(z.read("protocol/calibration-task.json"))
            fields = {k: task[k] for k in ("patch", "test_file", "code_file", "base_commit", "id")}
            files["working-source.json"] = z.read("protocol/working-source.json")
            image = decode(z.read("protocol/image-admission.json"))
        plan_raw = data.pop(key + "/plan.json")
        plan = decode(plan_raw)
        receipt_raw = data.pop(key + "/receipt.json")
        receipt = decode(receipt_raw)
        same(
            log["blocks"][i - 1],
            {
                "task": task["id"],
                "order": case["order"],
                "controller_completed": True,
                "provider_idle_after_block": True,
                "completed_responses": len(ARMS),
                "result_receipt_sha256": digest(receipt_raw),
            },
            "completed block",
        )
        same([case["plan_sha256"], receipt["frozen_plan_sha256"]], [digest(plan_raw)] * 2, "case plan")
        same([plan["real_task"]["id"], case["task"]], [task["id"]] * 2, "case identity")
        same(plan["provider_model"], reg["provider_model"], "provider identity")
        same(plan["revised_skill_sha256"], digest(candidate), "revision identity")
        same(sorted(receipt["native_grade_inputs"]), [a + ".json" for a in sorted(ARMS)], "prediction roster")
        draft = drafts[i, "s2-b0"]
        before = definitions(draft)
        feedback = {
            k: initial["attempts"][key + "/s2-b0"][k]
            for k in ("exit_code", "selected", "deselected", "events", "failures", "omitted_failures")
        }
        feedback["compile_error_line"] = original["diagnostics"][key + "/B0"]["syntax_error_line"]
        same(plan["feedback"], feedback, "draft diagnostics")
        same(plan["original_draft_sha256"], digest(draft), "initial draft")
        same(sorted(case["order"]), sorted(ARMS), "arms")
        same(receipt["scheduled_attempts"], len(ARMS), "attempt count")
        versions = set()
        for name, control in controls.items():
            run = test_run(data, key + "/" + name, files, fields, image, control)
            same(run["outcome"], CONTROL_OUTCOMES[name], "execution control")
            versions.add((run["python"], run["pytest"]))
        for arm, slot, attempt in zip(case["order"], plan["attempts"], receipt["results"], strict=True):
            same(slot["condition"], arm, "condition order")
            label = key + "/" + arm
            request = revised_request(source, arm, candidate.decode(), draft, feedback)
            same(
                [slot["task"], slot["seed"], slot["max_generated_tokens"]],
                [task["id"], request["options"]["seed"], request["options"]["num_predict"]],
                "task settings",
            )
            require(
                0 < attempt["controller_elapsed_seconds"] <= plan["limits"]["request_timeout_seconds"], "time budget"
            )
            raw = prediction(data.pop(label + "/response.json"), request, slot, attempt)
            row = test_run(data, label, files, fields, image, raw)
            versions.add((row["python"], row["pytest"]))
            after = definitions(raw)
            results[label] = {
                "outcome": row["outcome"],
                "events": row["events"],
                "prediction_sha256": digest(raw),
                "unchanged": raw == draft,
                "draft_definitions": before.total() if before is not None else None,
                "revised_definitions": after.total() if after is not None else None,
                "identical_definitions": (before & after).total() if before is not None and after is not None else None,
                **attempt["metrics"],
            }
        same(len(versions), 1, "test environment")
        for name in (*controls, *ARMS):
            for leaf in ("record.json", "stdout.native", "stderr.native"):
                data.pop(f"{key}/{name}/{leaf}")
    same(sorted(data), [], "unclaimed observations")
    same(len(results), reg["attempts"], "measured slots")
    return results


def summarize(results):
    scores = {}
    for arm in ARMS:
        rows = [results[f"case-{i}/{arm}"] for i in range(1, 5)]
        counts = Counter(row["outcome"] for row in rows)
        scores[arm] = {
            "scheduled": len(rows),
            "passed": counts["clean"] + counts["passed_with_exclusions"],
            "outcomes": dict(counts),
            "unchanged": sum(r["unchanged"] for r in rows),
            "generation_limit": sum(r["finish_reason"] == "length" for r in rows),
            "input_tokens": sum(r["prompt_tokens"] for r in rows),
            "output_tokens": sum(r["generated_tokens"] for r in rows),
            "duration_ns": sum(r["total_duration"] for r in rows),
            "calls_passed": sum(r["events"].get("call.passed", 0) for r in rows),
            "calls_failed": sum(r["events"].get("call.failed", 0) for r in rows),
        }

    def passes(arm):
        return [results[f"case-{i}/{arm}"]["outcome"] in ("clean", "passed_with_exclusions") for i in range(1, 5)]

    return {
        "by_condition": scores,
        "same_file_as_BR": {
            arm: sum(
                results[f"case-{i}/BR"]["prediction_sha256"] == results[f"case-{i}/{arm}"]["prediction_sha256"]
                for i in range(1, 5)
            )
            for arm in ARMS
            if arm != "BR"
        },
        "paired": {arm: history.paired(passes("BR"), passes(arm)) for arm in ARMS if arm != "BR"},
    }


if __name__ == "__main__":
    results = replay()
    summary = summarize(results)
    same(
        {"summary": summary, "attempts": results},
        decode((HERE / "observations.json").read_bytes()),
        "published comparison",
    )
    print(json.dumps(summary, indent=2))
