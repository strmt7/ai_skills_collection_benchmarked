"""Reproduce the recorded TestGenEval scores and verify prompt admission."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path.name}")
    return value


def archive_object(archive: zipfile.ZipFile, name: str) -> dict[str, Any]:
    value = json.loads(archive.read(name))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {name}")
    return value


def verify_prompt_context(
    record: dict[str, Any], archive: zipfile.ZipFile, tokenizer_path: Path | None
) -> list[dict[str, Any]]:
    """Check that the larger context is the only request change."""
    context = archive_object(archive, "context/qualified-context-mapping.json")
    if context != record["input_context_qualification"]:
        raise ValueError("The archived context mapping differs")
    estimate_name = "context/frozen-context-budget-review.json"
    estimate_raw = archive.read(estimate_name)
    estimates = archive_object(archive, estimate_name)
    if (
        context["frame_sha256"] != record["frame_sha256"]
        or context["tokenizer_review_sha256"] != digest(estimate_raw)
        or context["inferences_made_before_resealing"] != 0
        or estimates["inferences_made"] != 0
        or estimates["model_digest"] != record["model"]["digest"]
    ):
        raise ValueError("The context qualification is outside the frozen study")

    declared = {row["slot"]: row for row in estimates["rows"]}
    rows = {row["slot"]: row for row in context["rows"]}
    expected = set(range(12, 18))
    if declared.keys() != expected or rows.keys() != expected:
        raise ValueError("Context records do not cover the six Astroid slots")
    check = archive_object(archive, "context/prior-native-token-count-controls.json")
    sample = archive_object(archive, "context/live-context-first-observation.json")
    if len(check["historical_request_checks"]) != 12 or not all(
        row["native_minus_offline"][1] == 0 and row["full_budget_fits"] for row in check["historical_request_checks"]
    ):
        raise ValueError("The calibration lacks matching native token counts")
    (actual_model,) = sample["native_models"]
    (active_slot,) = sample["active_controller_slots"]
    if (
        actual_model["digest"] != record["model"]["digest"]
        or actual_model["context_length"] != context["qualified_context_tokens"]
        or active_slot["request_sha256"] != rows[active_slot["slot"]]["qualified_sha256"]
    ):
        raise ValueError("The observed engine context differs from the admitted request")

    tokenizer = None
    if tokenizer_path is not None:
        raw = tokenizer_path.read_bytes()
        if digest(raw) != estimates["tokenizer_sha256"]:
            raise ValueError("The publisher tokenizer bytes differ")
        from tokenizers import Tokenizer

        tokenizer = Tokenizer.from_str(raw.decode("utf-8"))
        tokenizer.no_truncation()
        tokenizer.no_padding()

    results = []
    for index in sorted(expected):
        slot = record["slots"][index]
        row = rows[index]
        limit = declared[index]
        budget = slot["max_generated_tokens"]
        arm = slot["condition"]
        prefix = f"budget-{budget}/{arm}"
        original_raw = archive.read(f"{prefix}/unlaunched-request.json")
        admitted_raw = archive.read(f"{prefix}/request.json")
        original = archive_object(archive, f"{prefix}/unlaunched-request.json")
        admitted = archive_object(archive, f"{prefix}/request.json")
        old_context = original["options"].pop("num_ctx")
        new_context = admitted["options"].pop("num_ctx")
        if original != admitted:
            raise ValueError(f"Request changed beyond context allocation for slot {index}")
        expected_count = row["conservative_prompt_tokens"]
        if (
            row["condition"] != arm
            or row["generated_token_cap"] != budget
            or admitted["options"]["num_predict"] != budget
            or old_context != context["unlaunched_context_tokens"]
            or new_context != context["qualified_context_tokens"]
            or limit["prompt_fits"]
            or not old_context < expected_count <= new_context - budget
            or limit["rendered_tokens_with_empty_thinking"] != expected_count
        ):
            raise ValueError(f"Prompt or generation budget differs for slot {index}")
        if (
            digest(original_raw) != row["original_sha256"]
            or row["original_sha256"] != slot["original_undersized_request_sha256"]
            or digest(admitted_raw) != row["qualified_sha256"]
            or row["qualified_sha256"] != slot["request_sha256"]
        ):
            raise ValueError(f"Request binding differs for slot {index}")
        if tokenizer is not None:
            system, user = (value["content"].strip() for value in admitted["messages"])
            rendered = (
                f"<|im_start|>system\n{system}<|im_end|>\n"
                f"<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
            )
            if len(tokenizer.encode(rendered, add_special_tokens=False).ids) != expected_count:
                raise ValueError(f"Recounted prompt tokens differ for slot {index}")

        if slot["native_score"] is None:
            continue
        model = slot["model"]
        native_name = f"{prefix}/response.native.json.txt"
        output_name = f"{prefix}/generated-tests.py.txt"
        response_raw = archive.read(native_name)
        response = archive_object(archive, native_name)
        metrics = model["metrics"]
        if (
            digest(response_raw) != model["response_sha256"]
            or digest(archive.read(output_name)) != model["prediction_sha256"]
            or response["prompt_eval_count"] != metrics["prompt_tokens"]
            or metrics["prompt_tokens"] != expected_count
            or response["eval_count"] != metrics["generated_tokens"]
            or response.get("done") is not True
            or response.get("done_reason") != metrics["finish_reason"]
            or not 0 <= metrics["generated_tokens"] <= budget
        ):
            raise ValueError(f"Native model receipt differs for slot {index}")
        results.append({"slot": index, "prompt_tokens": expected_count, "context_tokens": new_context})
    return results


def replay(
    evidence: Path, publisher: Path, tokenizer_path: Path | None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Verify every retained byte and recompute each recorded publisher score."""
    record = read_object(evidence / "observations.json")
    sources = read_object(evidence / "publisher-parser-sources.json")
    if record["publisher_revision"] != sources["revision"]:
        raise ValueError("Publisher revision differs from the score record")
    scheduled = record["slots"]
    actual = [row for row in scheduled if row["status"] == "measured-acceptance-coverage"]
    if (
        len(scheduled) != record["scheduled_slots"]
        or [row["slot_index"] for row in scheduled] != list(range(len(scheduled)))
        or len(actual) != record["measured_acceptance_coverage_rows"]
    ):
        raise ValueError("The scheduled and measured observation counts differ")

    with tempfile.TemporaryDirectory(prefix="testgeneval-astroid-replay-") as directory:
        workspace = Path(directory)
        package = workspace / "swebench_docker"
        package.mkdir()
        for name in ("__init__.py", "constants.py", "swebench_utils.py"):
            relative = "swebench_docker/" + name
            raw = (publisher / relative).read_bytes()
            if digest(raw) != sources["files"][relative]["sha256"]:
                raise ValueError(f"Publisher parser source differs: {name}")
            (package / name).write_bytes(raw)
        sys.path.insert(0, str(workspace))
        try:
            from swebench_docker.swebench_utils import get_eval_report, get_logs_eval

            with zipfile.ZipFile(evidence / "evidence.zip") as archive:
                manifest = record["evidence_member_sha256"]
                names = archive.namelist()
                if len(names) != len(manifest) or set(names) != set(manifest):
                    raise ValueError("The evidence member roster differs from the manifest")
                for name, expected in manifest.items():
                    member = archive.getinfo(name)
                    if member.file_size > 2 * 1024**2 or digest(archive.read(member)) != expected:
                        raise ValueError(f"Evidence bytes differ: {name}")
                if manifest["controls/acceptance.eval.log"] != record["publisher_calibration_log_sha256"]:
                    raise ValueError("Calibration log binding differs")
                native_control = archive.read("controls/acceptance.stdout.native")
                marker = b"NATIVE_CHECKPOINT_PROOF "
                reports = [
                    json.loads(line[len(marker) :]) for line in native_control.splitlines() if line.startswith(marker)
                ]
                if len(reports) != 1 or reports[0] != record["native_linux_checkpoint_control"]:
                    raise ValueError("The archived native checkpoint result differs")
                control = reports[0]
                if (
                    not control["native_rate_equal"]
                    or not control["checkpoint_rows_preserved"]
                    or control["completed_before_timeout"] + control["resumed_jobs"] != control["total_jobs"]
                    or control["benchmark_predictions_scored"] != 0
                ):
                    raise ValueError("The checkpoint control did not preserve the independent result")
                context = verify_prompt_context(record, archive, tokenizer_path)
                path = workspace / "publisher.eval.log"
                path.write_bytes(archive.read("controls/acceptance.eval.log"))
                controls = get_logs_eval(path.as_posix())
                plan = archive_object(archive, "protocol/control-plan.json")
                if controls["full"]["unfiltered_tests_passed"] != plan["expected_unfiltered_outcomes"]:
                    raise ValueError("The publisher control outcomes differ")
                replayed = []
                for entry in actual:
                    condition = entry["condition"]
                    budget = entry["max_generated_tokens"]
                    name = f"budget-{budget}/{condition}/publisher.eval.log"
                    if condition not in {"B0", "BK", "BC"} or budget not in {4096, 8192} or name != entry["native_log"]:
                        raise ValueError(f"Unexpected measured slot: {entry['slot_index']}")
                    if manifest[name] != entry["native_log_sha256"]:
                        raise ValueError(f"Slot log binding differs: {entry['slot_index']}")
                    path.write_bytes(archive.read(name))
                    parsed = get_logs_eval(path.as_posix())
                    if set(parsed) != {"full"} or {len(values) for values in parsed["full"].values()} != {1}:
                        raise ValueError(f"Expected one publisher score: {entry['slot_index']}")
                    row = {key: values[0] for key, values in parsed["full"].items()}
                    report = get_eval_report(parsed, {"task": {"baseline_covs": {}}}, "task")
                    if row != entry["native_score"] or report != entry["publisher_summary"]:
                        raise ValueError(f"Publisher result differs: {entry['slot_index']}")
                    if row["mutation_num"] != -1 or row["mutation_score"] != -1:
                        raise ValueError("Unexpected mutation result in an acceptance and coverage observation")
                    replayed.append(
                        {"slot_index": entry["slot_index"], "budget": budget, "condition": condition, **row}
                    )
        finally:
            sys.path.remove(str(workspace))
    return replayed, context


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publisher", type=Path, required=True, help="Checkout of the pinned TestGenEval revision")
    parser.add_argument(
        "--tokenizer", type=Path, help="Exact optional Qwen tokenizer for independent CPU token counting"
    )
    args = parser.parse_args(argv)
    rows, context = replay(Path(__file__).resolve().parent, args.publisher.resolve(strict=True), args.tokenizer)
    print(
        json.dumps(
            {
                "measured_acceptance_coverage_rows": len(rows),
                "rows": rows,
                "native_prompt_counts": context,
                "tokenizer_replayed": args.tokenizer is not None,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
