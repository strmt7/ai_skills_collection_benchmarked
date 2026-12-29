"""Replay strict IFEval on audited publisher windows. The native worker receives no arm labels."""

from __future__ import annotations

import logging
import random
import subprocess
import sys
from collections import Counter
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, Any

import muse_ifeval as native
from _confirmation import publisher_digest
from _muse_pair import ARMS, Pair, compare, completion, encode, pinned, sha256
from _trial_transcript import strict_json

if TYPE_CHECKING:
    from _muse_windows import Block


def grader_sha256() -> str:
    """Include the publisher constants, environment pins, decoding and grading policy."""
    files = ("_publisher_ifeval.py", "muse_ifeval.py", "_muse_pair.py", "_trial_transcript.py")
    return sha256(encode({name: sha256(Path(__file__).with_name(name).read_bytes()) for name in files}))


def check_grader(drafts: dict[str, dict[str, Any]]) -> None:
    if "ifeval" not in drafts or drafts["ifeval"]["grader_sha256"] != grader_sha256():
        raise ValueError("Missing IFEval or different grader")


def _frame(assets: Path) -> dict[str, dict[str, Any]]:
    raw = pinned(assets / "input_data.jsonl", native.FRAME)
    rows = (strict_json(line) for line in raw.splitlines())
    return {publisher_digest("ifeval", str(row["key"])): row for row in rows}


class _Exceptions(logging.Handler):
    """Count the pinned verifier's fallback without formatting its private log arguments."""

    count = 0

    def emit(self, record: logging.LogRecord) -> None:
        if record.msg != "Unable to detect language for text %s due to %s":
            raise ValueError("Unexpected verifier error")
        self.count += 1


def _grade(scorer: Any, errors: _Exceptions, row: dict[str, Any], answer: str) -> dict[str, Any]:
    random.seed(0)
    errors.count = 0
    bits = native.strict(scorer, row, answer)
    return dict(bits=bits, detector_errors=errors.count)


def worker() -> None:
    """Fresh interpreter only. Keep the scorer, tokenizer and logging state out of the controller."""
    request = strict_json(sys.stdin.buffer.read())
    if request["grader"] != grader_sha256():
        raise ValueError("Grader changed")
    assets = Path(request["assets"])
    rows = _frame(assets)
    errors = _Exceptions(logging.ERROR)
    logging.basicConfig(handlers=[errors], force=True)
    with native.publisher(assets, Path(request["tokenizers"])) as scorer:
        import_module("langdetect").DetectorFactory.seed = 0
        native.qualify(scorer)
        control = dict(
            key=0,
            prompt="Respond in English.",
            instruction_id_list=["language:response_language"],
            kwargs=[{"language": "en"}],
        )
        for answer, expected in (("", False), ("12345", True)):
            if _grade(scorer, errors, control, answer) != dict(bits=[expected], detector_errors=int(expected)):
                raise ValueError("Unexpected language detector behavior")
        grades = [
            dict(binding=sha256(encode(call)), **_grade(scorer, errors, rows[call[0]], call[1]))
            for call in request["calls"]
        ]
    sys.stdout.buffer.write(encode(grades))


def replay(assets: Path, tokenizers: Path, python: Path, calls: list[tuple[str, str]]) -> list[dict[str, Any]]:
    """With no calls, qualify the exact scorer before freezing any requests."""
    request = dict(assets=str(assets), tokenizers=str(tokenizers), grader=grader_sha256(), calls=calls)
    code = "import sys; sys.path.insert(0,sys.argv[1]); from _publisher_ifeval import worker; worker()"
    try:
        result = subprocess.run(
            [str(python), "-I", "-B", "-c", code, str(Path(__file__).resolve().parent)],
            input=encode(request),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=300,
            check=True,
        )
    except subprocess.SubprocessError:
        raise ValueError("Native IFEval replay failed") from None
    grades = strict_json(result.stdout)
    rows = _frame(assets)
    if not isinstance(grades, list) or len(grades) != len(calls):
        raise ValueError("Incomplete IFEval replay")
    for call, grade in zip(calls, grades, strict=True):
        bits, errors = grade["bits"], grade["detector_errors"]
        if (
            grade["binding"] != sha256(encode(call))
            or not isinstance(bits, list)
            or len(bits) != len(rows[call[0]]["instruction_id_list"])
            or any(type(bit) is not bool for bit in bits)
            or type(errors) is not int
            or not 0 <= errors <= sum(bits)
        ):
            raise ValueError("Invalid native IFEval result")
    return grades


def score(
    assets: Path,
    tokenizers: Path,
    python: Path,
    responses: Path,
    blocks: dict[str, Block],
    audited: dict[str, dict[int, str]],
    drafts: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Keep the original prompt denominator and separate correlated instruction counts."""
    check_grader(drafts)
    draft = drafts["ifeval"]
    slots = []
    calls = []
    usage = {a: Counter(prompt_tokens=0, generated_tokens=0, truncated=0) for a in ARMS}
    for window, (plan, _) in blocks.items():
        if plan["benchmark"] != "ifeval":
            continue
        for slot in plan["schedule"]:
            n, arm = slot["position"], slot["condition"]
            raw = pinned(responses / window / f"{n:03}.response.json", audited[window][n])
            text, meta = completion(raw)
            calls.append((slot["task_id"], text.decode()))
            slots.append((slot["task_id"], arm))
            usage[arm]["truncated"] += meta["finish_reason"] == "length"
            for field in ("prompt_tokens", "generated_tokens"):
                usage[arm][field] += meta[field]

    grades = replay(assets, tokenizers, python, calls)
    observations: dict[str, dict[str, Any]] = {}
    counts = dict.fromkeys(ARMS, 0)
    errors = {arm: Counter(exceptions=0, affected_prompts=0, affected_passes=0) for arm in ARMS}
    for (key, arm), grade in zip(slots, grades, strict=True):
        row = observations.setdefault(key, {})
        if arm in row:
            raise ValueError("Repeated IFEval observation")
        bits, exceptions = grade["bits"], grade["detector_errors"]
        row[arm] = bits
        counts[arm] += sum(bits)
        errors[arm].update(
            exceptions=exceptions,
            affected_prompts=int(exceptions > 0),
            affected_passes=int(exceptions > 0 and all(bits)),
        )

    pairs = []
    matched: list[Pair] = []
    order: dict[str, list[Pair]] = {}
    assigned = 0
    for task in draft["pairs"]:
        row = observations.pop(task["publisher_id_sha256"])
        if set(row) != set(ARMS) or len(row["default"]) != len(row["collection"]):
            raise ValueError("Incomplete IFEval pair")
        assigned += len(row["default"])
        result = {arm: all(row[arm]) for arm in ARMS}
        pairs.append({**task, **result})
        matched.append({arm: {"strict": result[arm]} for arm in ARMS})
        order.setdefault(next(iter(row)), []).append(matched[-1])
    if observations or not assigned:
        raise ValueError("Unexpected IFEval coverage")
    report = dict(
        overall=compare(matched, "strict"),
        by_first={arm: compare(group, "strict") for arm, group in order.items()},
        strict_instruction=dict(
            counts=counts,
            assigned_per_condition=assigned,
            percent={a: round(100 * counts[a] / assigned, 2) for a in ARMS},
            delta_pp=round(100 * (counts["collection"] - counts["default"]) / assigned, 2),
        ),
        language_detection=errors,
        usage=usage,
    )
    return {"ifeval": report}, {"ifeval": dict(draft, pairs=pairs)}
