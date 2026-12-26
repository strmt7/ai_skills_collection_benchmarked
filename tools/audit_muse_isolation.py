"""Check private Muse request isolation and report cache counts without releasing any conversation text."""

from __future__ import annotations

import argparse
import json
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from _muse_pair import ARMS, bound_replies, completion, encode, options, pinned, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path
from verify_muse_inputs import EXPECTED, fingerprint, inputs

PLANS = {
    "python": "6b5e4baca38746b73250616c7e36fbe1aa24aa6ea2ebf5a63cf88a2f72bd2673",
    "reasoning": "c7936ec91af3074098db3fa955df4e1c7133a4b70882ed10c620d8b9f3bf9d59",
    "ifeval": "15a6f1fc073e891c7dc995384ba26ff4b84b2358634f2e824a73a47926d41c5c",
    "ifeval-followup": "99efbf19ed0f106c179166807cd47775218b2381bdf4ce59a82956d60c138f1e",
    "aime25": "1a59dcb831d191900d32b97ec6fb0cf8486897dd03c517934e1fed9ec3a2eae0",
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
    with checked_path(responses / "000.meta.json").open("rb") as stream:
        meta = strict_json(stream.read(8193))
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


def audit(study: str, assets: Path, directory: Path, responses: Path) -> dict[str, Any]:
    plan = strict_json(pinned(directory / "plan.json", PLANS[study]))
    requests = messages(study, plan, assets)
    replies = bound_replies(directory, responses, plan, requests)
    control, start_meta = readiness(plan["options"], PLANS[study], responses)
    ids = {control["id"]}
    counts: dict[str, Counter[int]] = {arm: Counter() for arm in ARMS}
    switches: dict[str, Counter[int]] = {arm: Counter() for arm in ARMS}
    revisions = {start_meta["profile_revision"]}
    deltas: Counter[int] = Counter()
    lengths: dict[str, int] = {}
    previous = ""
    last = datetime.fromisoformat(start_meta["start"])
    for i, raw in replies.items():
        completion(raw)
        response = strict_json(raw)
        identifier = response["id"]
        path = checked_path(responses / f"{i:03d}.meta.json")
        with path.open("rb") as stream:
            meta = strict_json(stream.read(8193))
        if meta["response_sha256"] != sha256(raw) or meta["request_sha256"] != sha256(requests[i - 1]):
            raise ValueError("Evidence changed")
        start = datetime.fromisoformat(meta["start"])
        if start.tzinfo is None or start <= last:
            raise ValueError("Unordered starts")
        last = start
        if not isinstance(identifier, str) or not identifier or identifier in ids or not meta["profile_revision"]:
            raise ValueError("Invalid response identity")
        ids.add(identifier)
        revisions.add(meta["profile_revision"])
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
    if len(revisions) != 1:
        raise ValueError("Profile changed")
    return {
        "study": study,
        "requests": len(replies),
        "messages_sha256": EXPECTED[study],
        "plan_sha256": PLANS[study],
        "readiness_cached_tokens": cached(control),
        "paired_prompt_token_deltas": deltas,
        "cached_tokens_histogram": counts,
        "after_other_condition": switches,
        "server_reset_verified": False,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--study", required=True, choices=tuple(PLANS))
    for arg in ("assets", "directory", "responses"):
        parser.add_argument("--" + arg, required=True, type=Path)
    parser.add_argument("--json", action="store_true", help="Include aggregate cache counters")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = audit(args.study, args.assets, args.directory, args.responses)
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
