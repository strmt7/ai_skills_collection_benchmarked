"""Replay GSM8K and three BBH task groups after a complete publisher delivery audit."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import muse_reasoning as reasoning
from _confirmation import publisher_digest
from _muse_pair import ARMS, Pair, compare, completion, encode, pinned, sha256
from _muse_windows import Block
from _trial_transcript import strict_json

FAMILIES = {"gsm8k", "bbh"}


def grader_sha256() -> str:
    """Commit to the scoring code, the response decoder and the exact answer parser."""
    files = ("_publisher_reasoning.py", "muse_reasoning.py", "_muse_pair.py", "_trial_transcript.py")
    return sha256(encode({name: sha256(Path(__file__).with_name(name).read_bytes()) for name in files}))


def check_grader(drafts: dict[str, dict[str, Any]]) -> set[str]:
    """Fail before writing requests if the selected grader differs from the reviewed one."""
    digest = grader_sha256()
    selected = drafts.keys() & FAMILIES
    if not selected or any(drafts[f]["grader_sha256"] != digest for f in selected):
        raise ValueError("Missing reasoning family or different grader")
    return selected


def targets(assets: Path) -> dict[str, tuple[str, str]]:
    """Read references separately, never from a supplied answer key or request body."""
    answers: dict[str, tuple[str, str]] = {}
    for (name, digest), group in zip(reasoning.DATA.items(), reasoning.NAMES, strict=True):
        raw = pinned(assets / name, digest)
        if name == "test.jsonl":
            family = "gsm8k"
            expected = [strict_json(line)["answer"] for line in raw.splitlines()]
        else:
            family = "bbh"
            expected = [row["target"] for row in strict_json(raw)["examples"]]
        for index, value in enumerate(expected):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Missing publisher target")
            answers[publisher_digest(family, f"{name}/{index}")] = group, value
    return answers


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    pairs: list[Pair] = [{arm: {"exact": row[arm]} for arm in ARMS} for row in rows]
    return compare(pairs, "exact")


def score(
    assets: Path,
    responses: Path,
    blocks: dict[str, Block],
    audited: dict[str, dict[int, str]],
    drafts: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Score only the audited bytes. Retain every task, including empty and truncated answers."""
    selected = check_grader(drafts)
    answers = targets(assets)
    observations: dict[str, dict[str, bool]] = {}
    first: dict[str, str] = {}
    costs = {
        family: {arm: Counter(prompt_tokens=0, generated_tokens=0, truncated=0) for arm in ARMS} for family in selected
    }
    for window, (plan, _) in blocks.items():
        family = plan["benchmark"]
        if family not in selected:
            continue
        for slot in plan["schedule"]:
            n, key, arm = slot["position"], slot["task_id"], slot["condition"]
            group, target = answers[key]
            first.setdefault(key, arm)
            row = observations.setdefault(key, {})
            if arm in row or arm not in ARMS:
                raise ValueError("Invalid paired observation")
            raw = pinned(responses / window / f"{n:03}.response.json", audited[window][n])
            text, meta = completion(raw)
            row[arm] = reasoning.correct(group, text.decode(), target)
            usage = costs[family][arm]
            usage["truncated"] += meta["finish_reason"] == "length"
            for field in ("prompt_tokens", "generated_tokens"):
                usage[field] += meta[field]

    reports = {}
    outcomes = {}
    for family in sorted(selected):
        pairs = []
        groups: dict[str, list[dict[str, Any]]] = {}
        order: dict[str, list[dict[str, Any]]] = {}
        for task in drafts[family]["pairs"]:
            identity = task["publisher_id_sha256"]
            result = observations.pop(identity)
            if set(result) != set(ARMS):
                raise ValueError("Incomplete pair")
            record = {**task, **result}
            pairs.append(record)
            order.setdefault(first[identity], []).append(record)
            groups.setdefault(answers[identity][0], []).append(record)
        outcomes[family] = dict(drafts[family], pairs=pairs)
        reports[family] = dict(
            overall=_metrics(pairs),
            groups={name: _metrics(rows) for name, rows in groups.items()},
            by_first={arm: _metrics(rows) for arm, rows in order.items()},
            usage=costs[family],
        )
    if observations:
        raise ValueError("Unassigned response")
    return reports, outcomes
