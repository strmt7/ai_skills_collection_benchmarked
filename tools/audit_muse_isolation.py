"""Check private Muse request isolation and report cache counts without releasing any conversation text."""

from __future__ import annotations

import argparse
import json
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import muse_aime as aime
from _muse_pair import ARMS, bound_records, completion, encode, options, pinned, read_metadata, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from verify_muse_inputs import EXPECTED, fingerprint, inputs

PLANS = {
    "bigcodebench-order": "db01e6fcdb906488a4add5062e30eee1ce07eaea029fdbf9222e2ac5f3f61a1a",
    "bigcodebench": "ac6aa24eaa0d27d914247c313f538b86d64b902bfddc270d3bb6f9b732787999",
    "python-transfer": "98791f56f429e8fdb9716487fdf7a9254cc9ebc975fa0ecec8bd1148e50947a4",
    "python": "6b5e4baca38746b73250616c7e36fbe1aa24aa6ea2ebf5a63cf88a2f72bd2673",
    "reasoning": "c7936ec91af3074098db3fa955df4e1c7133a4b70882ed10c620d8b9f3bf9d59",
    "ifeval": "15a6f1fc073e891c7dc995384ba26ff4b84b2358634f2e824a73a47926d41c5c",
    "ifeval-followup": "99efbf19ed0f106c179166807cd47775218b2381bdf4ce59a82956d60c138f1e",
    "aime25": "1a59dcb831d191900d32b97ec6fb0cf8486897dd03c517934e1fed9ec3a2eae0",
    "aime26": "41ab3218230fc72d136c597a17625cb09eb5de4bf1ea1c8aeebffb679c934457",
}


def messages(study: str, plan: dict[str, Any], assets: Path) -> list[bytes]:
    """Require the whole request to match, including one role and no other fields or session handles."""
    tasks, guide = inputs(study, assets)
    settings = options(plan["options"]["model"])
    if (
        fingerprint(tasks, guide) != EXPECTED[study]
        or sha256(guide) != plan["guide_sha256"]
        or encode(settings) != encode(plan["options"])
        or len(plan["schedule"]) != len(tasks) * 2
    ):
        raise ValueError("Unexpected assignment")
    requests: list[bytes] = []
    for task, guided_first in tasks:
        if guide.decode() in task:
            raise ValueError("Guide in baseline")
        for arm in ARMS[::-1] if guided_first else ARMS:
            slot = plan["schedule"][len(requests)]
            content = (guide.decode() + "\n\n" if arm == "collection" else "") + task
            raw = encode({**settings, "messages": [{"role": "user", "content": content}]})
            if (
                slot["condition"] != arm
                or slot["position"] != len(requests) + 1
                or slot["request_sha256"] != sha256(raw)
            ):
                raise ValueError("Unexpected user request")
            requests.append(raw)
    return requests


def cached(response: dict[str, Any]) -> int:
    """Compare both server counters. Their agreement cannot establish what the cache contained."""
    usage = response["usage"]
    timings = response["timings"]
    count = usage["prompt_tokens_details"]["cached_tokens"]
    fresh = timings["prompt_n"]
    if (
        any(
            type(n) is not int or n < 0
            for n in (count, fresh, timings["cache_n"], timings["predicted_n"], usage["total_tokens"])
        )
        or count != timings["cache_n"]
        or fresh + count != usage["prompt_tokens"]
        or timings["predicted_n"] != usage["completion_tokens"]
        or usage["total_tokens"] != usage["prompt_tokens"] + usage["completion_tokens"]
    ):
        raise ValueError("Inconsistent accounting")
    return count


def readiness(settings: dict[str, Any], plan_hash: str, responses: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify the unscored single-word control independently of the task messages."""
    header = {k: settings[k] for k in ("model", "reasoning_effort", "stream", "max_tokens")}
    header["messages"] = [{"role": "user", "content": "Reply with the single word READY."}]
    request = json.dumps(header, separators=(",", ":")).encode()
    meta = read_metadata(responses / "000.meta.json")
    raw = pinned(responses / "000.response.json", meta["response_sha256"])
    text, info = completion(raw)
    if (
        meta["position"] != 0
        or meta["request_sha256"] != sha256(request)
        or meta["plan_sha256"] != plan_hash
        or meta["resolved"] != info["model"]
        or info["finish_reason"] != "stop"
        or text.strip() != b"READY"
    ):
        raise ValueError("Invalid readiness control")
    return strict_json(raw), meta


def identifier(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected a nonempty identifier")
    return value


def verify_run(responses: Path, records: list[dict[str, Any]], *, pending: bytes | None = None) -> str:
    """Bind the control and all completions to one serial run, including failed-attempt detection."""
    for kind in ("attempt", "meta", "response"):
        size = len(records) + int(kind == "attempt" and pending is not None)
        expected = {f"{i:03}.{kind}.json" for i in range(size)}
        if {path.name for path in responses.glob(f"*.{kind}.json")} != expected:
            raise ValueError("Unexpected record inventory")
    if any(responses.glob("*.retry")):
        raise ValueError("Unexpected retry")
    run_id = identifier(records[0]["run_id"])
    fields = ("run_id", "position", "start", "plan_sha256", "profile_revision", "request_sha256")
    previous_end = None
    for position, meta in enumerate(records):
        attempt = read_metadata(responses / f"{position:03}.attempt.json")
        if meta["run_id"] != run_id or encode(attempt) != encode({key: meta[key] for key in fields}):
            raise ValueError("Inconsistent attempt")
        start = datetime.fromisoformat(meta["start"])
        end = datetime.fromisoformat(meta["end"])
        if start.tzinfo is None or end.tzinfo is None or end < start or (previous_end and start < previous_end):
            raise ValueError("Invalid request interval")
        elapsed = meta["elapsed_ms"]
        if type(elapsed) is not int or not 0 <= elapsed <= 900000:
            raise ValueError("Invalid request duration")
        previous_end = end
    if pending is not None:
        attempt = read_metadata(responses / f"{len(records):03}.attempt.json")
        start = datetime.fromisoformat(attempt["start"])
        expected_attempt = dict(
            run_id=run_id,
            position=len(records),
            start=attempt["start"],
            plan_sha256=records[0]["plan_sha256"],
            profile_revision=records[0]["profile_revision"],
            request_sha256=sha256(pending),
        )
        if (
            encode(attempt) != encode(expected_attempt)
            or start.tzinfo is None
            or previous_end is None
            or start < previous_end
        ):
            raise ValueError("Invalid unanswered attempt")
        return sha256(encode({"completed": records, "unanswered": attempt}))
    # Each record includes the original request, response and plan hashes.
    return sha256(encode(records))


def grade_aime26(
    assets: Path, plan: dict[str, Any], replies: dict[int, bytes], records: list[dict[str, Any]], digest: str
) -> dict[str, Any]:
    """Pass the already audited bytes to the frozen scorer. Never re-open a response file."""
    dataset, revision, files = aime.sources("aime26")
    rows = aime.frame(pinned(assets / dataset, files[dataset]))
    score = aime.publisher(pinned(assets / "utils.py", files["utils.py"]))
    result = aime.summarize(rows, plan, replies, score)
    elapsed: Counter[str] = Counter()
    truncated = []
    for slot, meta in zip(plan["schedule"], records[1:], strict=True):
        elapsed[slot["condition"]] += meta["elapsed_ms"]
        _, usage = completion(replies[slot["position"]])
        truncated.append(usage["finish_reason"] == "length")
    for arm in ARMS:
        result["usage"][arm]["elapsed_ms"] = elapsed[arm]
    return {
        "schema_version": 1,
        "scope": plan["scope"],
        "native_source": aime.HARNESS,
        "dataset_revision": revision,
        "guide_sha256": plan["guide_sha256"],
        "guided_first_rows": plan["guided_first_rows"],
        "records_sha256": digest,
        "truncated_in_assignment_order": truncated,
        **result,
    }


def verify_responses(
    study: str, assets: Path, directory: Path, responses: Path, *, score: bool = False
) -> tuple[dict[str, Any], dict[int, str]]:
    """Only complete studies can return response hashes for offline grading."""
    return _inspect(study, assets, directory, responses, score=score, interrupted=False)


def _inspect(
    study: str, assets: Path, directory: Path, responses: Path, *, score: bool, interrupted: bool
) -> tuple[dict[str, Any], dict[int, str]]:
    if score and (study != "aime26" or interrupted):
        raise ValueError("Scoring requires the 2026 run records")
    plan = strict_json(pinned(directory / "plan.json", PLANS[study]))
    requests = messages(study, plan, assets)
    control, start_meta = readiness(plan["options"], PLANS[study], responses)
    ids = {identifier(control["id"])}
    counts: dict[str, Counter[int]] = {arm: Counter() for arm in ARMS}
    switches: dict[str, Counter[int]] = {arm: Counter() for arm in ARMS}
    revision = identifier(start_meta["profile_revision"])
    deltas: Counter[int] = Counter()
    lengths: dict[str, int] = {}
    previous = ""
    last = datetime.fromisoformat(start_meta["start"])
    serial = study in ("aime26", "python-transfer", "bigcodebench", "bigcodebench-order")
    records = [start_meta]
    replies: dict[int, bytes] = {}
    digests: dict[int, str] = {}
    if interrupted and not serial:
        raise ValueError("Interruption checks require a serial run")
    for i, raw, meta in bound_records(directory, responses, plan, requests, allow_missing=interrupted):
        if i != len(digests) + 1:
            raise ValueError("Missing earlier completion")
        completion(raw)
        response = strict_json(raw)
        identity = identifier(response["id"])
        start = datetime.fromisoformat(meta["start"])
        if start.tzinfo is None or start <= last:
            raise ValueError("Unordered starts")
        last = start
        if identity in ids or identifier(meta["profile_revision"]) != revision:
            raise ValueError("Invalid response identity")
        ids.add(identity)
        n = cached(response)
        arm = plan["schedule"][i - 1]["condition"]
        lengths[arm] = response["usage"]["prompt_tokens"]
        if i % 2 == 0:
            deltas[lengths["collection"] - lengths["default"]] += 1
            lengths.clear()
        counts[arm][n] += 1
        if previous and previous != arm:
            switches[arm][n] += 1
        previous = arm
        digests[i] = meta["response_sha256"]
        if serial:
            records.append(meta)
            if score:
                replies[i] = raw
    result: dict[str, Any] = {
        "study": study,
        "requests": len(requests),
        "messages_sha256": EXPECTED[study],
        "plan_sha256": PLANS[study],
        "readiness_cached_tokens": cached(control),
        "paired_prompt_token_deltas": deltas,
        "cached_tokens_histogram": counts,
        "after_other_condition": switches,
        "server_reset_verified": False,
    }
    if interrupted:
        completed = len(digests)
        if completed == len(requests):
            raise ValueError("No outstanding request")
        digest = verify_run(responses, records, pending=requests[completed])
        return dict(
            scope="unanswered_attempt",
            study=study,
            complete=False,
            scorable=False,
            plan_sha256=PLANS[study],
            messages_sha256=EXPECTED[study],
            assigned=len(requests),
            completed=completed,
            unanswered_position=completed + 1,
            unattempted=len(requests) - completed - 1,
            complete_pairs=completed // 2,
            prefix_sha256=digest,
            server_reset_verified=False,
        ), {}
    if serial:
        digest = verify_run(responses, records)
        result["records_sha256"] = digest
        if score:
            result["grades"] = grade_aime26(assets, plan, replies, records, digest)
    return result, digests


def audit(study: str, assets: Path, directory: Path, responses: Path, *, score: bool = False) -> dict[str, Any]:
    result, _ = verify_responses(study, assets, directory, responses, score=score)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--study", required=True, choices=tuple(PLANS))
    for arg in ("assets", "directory", "responses"):
        parser.add_argument("--" + arg, required=True, type=Path)
    parser.add_argument("--json", action="store_true", help="Include aggregate cache counters")
    parser.add_argument(
        "--interrupted",
        action="store_true",
        help="With --json, check a serial prefix and one unanswered attempt without scoring",
    )
    parser.add_argument("--score", action="store_true", help="With --json, score the same audited AIME 2026 replies")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if (args.interrupted or args.score) and not args.json:
            raise ValueError("This operation requires JSON output")
        if args.interrupted:
            result, _ = _inspect(
                args.study, args.assets, args.directory, args.responses, score=args.score, interrupted=True
            )
        else:
            result = audit(args.study, args.assets, args.directory, args.responses, score=args.score)
    except (*REPORT_ERRORS, RuntimeError, subprocess.SubprocessError):
        print(json.dumps({"ok": False}) if args.json else "Request audit failed or evidence incomplete.")
        return 1
    if args.json:
        print(json.dumps({"ok": True, **result}, indent=2))
    else:
        print(f"Verified {result['requests']} isolated request bodies. Server-side reset remains unverified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
