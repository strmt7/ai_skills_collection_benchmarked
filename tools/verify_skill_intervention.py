#!/usr/bin/env python3
"""Verify one frozen chat request pair against a committed skill package."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from _overlay_inventory import MANIFEST_PATH
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from validate_improved_skills import package_inventory

ROOT = Path(__file__).resolve().parents[1]
MAX_REQUEST_BYTES = 1024**2


class RequestMismatch(ValueError):
    """Report a fixed public diagnostic without quoting private input."""


def _encode(value: dict[str, Any]) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def _request(raw: bytes) -> dict[str, Any]:
    """Accept the initial two-message, compact UTF-8 request profile only."""
    if not 0 < len(raw) <= MAX_REQUEST_BYTES:
        raise RequestMismatch("Invalid request size")
    value = strict_json(raw.decode("utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("model"), str) or not value["model"].strip():
        raise RequestMismatch("Missing model")
    # Require the same encoding as the collector. Reject lossy numeric round trips.
    if _encode(value) != raw:
        raise RequestMismatch("Noncanonical request")
    messages = value.get("messages")
    if not isinstance(messages, list) or len(messages) != 2:
        raise RequestMismatch("Expected one system and one user message")
    for item, role in zip(messages, ("system", "user"), strict=True):
        if (
            not isinstance(item, dict)
            or set(item) != {"role", "content"}
            or item["role"] != role
            or not isinstance(item["content"], str)
            or not item["content"].strip()
        ):
            raise RequestMismatch("Unexpected message")
    return value


def verify_pair(root: Path, commit: str, skill_id: str, baseline: bytes, guided: bytes) -> dict[str, str]:
    """Require the only wire change to be the exact committed entrypoint after two line feeds."""
    if not commit:
        raise RequestMismatch("Missing collection commit")
    plain = _request(baseline)
    candidate = _request(guided)
    system = plain["messages"][0]["content"]
    prefix = system + "\n\n"
    amended = candidate["messages"][0]["content"]
    if not amended.startswith(prefix):
        raise RequestMismatch("Changed baseline instructions")
    addition = amended[len(prefix) :]
    if not addition.strip() or any(addition in message["content"] for message in plain["messages"]):
        raise RequestMismatch("Absent or repeated guidance")
    candidate["messages"][0]["content"] = system
    if _encode(candidate) != baseline:
        raise RequestMismatch("Other request fields changed")
    inventory = package_inventory(root / MANIFEST_PATH, skill_id, root, commit=commit)
    identity = inventory["files"]["SKILL.md"]
    digest = hashlib.sha256(addition.encode()).hexdigest()
    if digest != identity["raw_sha256"]:
        raise RequestMismatch("Guidance differs from the committed skill")
    return {
        "collection_commit": inventory["collection_commit"],
        "skill_id": skill_id,
        "entrypoint": inventory["overlay_path"] + "/SKILL.md",
        "git_blob": identity["git_blob"],
        "instruction_sha256": digest,
        "baseline_sha256": hashlib.sha256(baseline).hexdigest(),
        "guided_sha256": hashlib.sha256(guided).hexdigest(),
    }


def _read(path: Path) -> bytes:
    if not path.is_file():
        raise RequestMismatch("Expected a request file")
    with path.open("rb") as stream:
        return stream.read(MAX_REQUEST_BYTES + 1)


def build_parser() -> argparse.ArgumentParser:
    """Build the read-only request checker."""
    parser = ReportParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True)
    parser.add_argument("--commit", required=True, help="Full collection commit ID")
    parser.add_argument("--skill", required=True, help="Exact catalog ID")
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--guided", type=Path, required=True)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Report only identities. File paths and private message contents stay local."""
    args = build_parser().parse_args(argv)
    try:
        result = verify_pair(ROOT, args.commit, args.skill, _read(args.baseline), _read(args.guided))
    except (*REPORT_ERRORS, subprocess.SubprocessError) as exc:
        message = str(exc) if isinstance(exc, RequestMismatch) else "Cannot read the request pair or committed package"
        print(json.dumps({"ok": False, "errors": [message]}) if args.json else message)
        return 1
    print(json.dumps({"ok": True, **result}) if args.json else f"Verified {result['entrypoint']} at {args.commit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
