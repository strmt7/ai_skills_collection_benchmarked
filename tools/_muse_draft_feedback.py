"""Ordinary-test evidence for PHP-CS-Fixer drafts. No model or publisher verdict access."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import qualify_muse_feedback as ordinary
from _muse_installed import MAX_DRAFT, REVIEW
from _muse_pair import encode, sha256
from _swebench_editor import InvalidEdit, render
from _trial_transcript import strict_json

SENTINEL = "src/Console/Command/FixCommand.php"


@dataclass(frozen=True)
class Draft:
    patch: bytes
    runner: bytes
    sources: tuple[str, ...]
    files_sha256: str

    def record(self) -> dict[str, Any]:
        return {
            "patch_sha256": sha256(self.patch),
            "runner_sha256": sha256(self.runner),
            "files_sha256": self.files_sha256,
            "sources": list(self.sources),
        }

    def matches(self, patch: bytes, changed: dict[str, bytes]) -> bool:
        """Review can change the edit. A test observation belongs to exact submitted bytes."""
        return self.patch == patch and self.files_sha256 == file_digest(changed)


def file_digest(files: dict[str, bytes]) -> str:
    return sha256(encode({name: sha256(data) for name, data in files.items()}))


def prepare(reply: bytes, files: dict[str, str], shown: dict[str, list[str]]) -> tuple[Draft | None, str]:
    """Choose tests from the draft alone, before reading review or grading outcomes."""
    if len(reply.decode()) > MAX_DRAFT:
        return None, "oversize"
    try:
        patch, changed = render(reply, files, shown)
    except InvalidEdit:
        return None, "editor_rejected"
    targets = dict(changed)
    if len(targets) == 1 and SENTINEL not in targets and SENTINEL in files:
        targets[SENTINEL] = files[SENTINEL].encode()
    if len(targets) != 2:
        return None, "unsupported_targets"
    return Draft(patch, ordinary.script(targets), tuple(sorted(changed)), file_digest(changed)), "applicable"


def compare_file(before: dict[str, Any], after: dict[str, Any]) -> str:
    """Only compare complete runs with exactly the same case identities and a green base."""
    if "missing" in (before["state"], after["state"]):
        return "missing"
    if "incomplete" in (before["state"], after["state"]):
        return "incomplete"
    if before["identities_sha256"] != after["identities_sha256"]:
        return "inventory_changed"
    if before["exit"] != 0 or set(before["counts"]) != {"pass"}:
        return "baseline_not_clean"
    if before == after:
        return "passed"
    counts = after["counts"]
    if after["exit"] == 1 and "failure" in counts and set(counts) <= {"failure", "pass"}:
        return "assertion_failed"
    if after["exit"] == 2 and "error" in counts and set(counts) <= {"error", "failure", "pass"}:
        return "test_error"
    return "inconclusive"


def observation(draft: Draft, original: bytes, edited: bytes) -> dict[str, Any]:
    """Project only fixed labels and numeric counts into review text. Never forward test output."""
    before = ordinary.inspect(original)
    after = ordinary.inspect(edited)
    if before["version"] != after["version"]:
        raise ValueError("Project test runner changed")
    targets = sorted((*draft.sources, SENTINEL)) if len(draft.sources) == 1 else draft.sources
    states = []
    lines = ["Ordinary project tests on your draft. These checks do not establish that the issue is fixed."]
    for name, left, right in zip(targets, before["files"], after["files"], strict=True):
        state = compare_file(left, right)
        states.append(state)
        label = name if name in draft.sources else "Unchanged control"
        if state in ("passed", "assertion_failed", "test_error"):
            failures = right["counts"].get("failure", 0)
            errors = right["counts"].get("error", 0)
            lines.append(
                f"{label} | previously passing tests {right['tests']} | assertion failures {failures} | errors {errors}"
            )
        else:
            lines.append(f"{label} could not be compared ({state}).")
    return {
        "original": before,
        "edited": after,
        "states": states,
        "all_passed": all(state == "passed" for state in states),
        "review": "\n".join(lines),
    }


def review_request(base: bytes, draft: Draft, original: bytes, edited: bytes) -> tuple[bytes, dict[str, Any]]:
    """Construct a prospective review without sending it. Only the normalized summary enters the request."""
    payload = strict_json(base)
    (message,) = payload["messages"]
    text = message["content"]
    if message["role"] != "user" or not text.endswith(REVIEW):
        raise ValueError("Unexpected review request")
    result = observation(draft, original, edited)
    message["content"] = text.removesuffix(REVIEW) + result["review"] + "\n\n" + REVIEW
    return encode(payload), result
