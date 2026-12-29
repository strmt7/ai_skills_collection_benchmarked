"""One-task sensitivity checks on verified, matched attempts. No model or network calls."""

from collections.abc import Iterable, Mapping
from typing import Any

_STATUSES = {"task_passed", "task_failed", "invalid_scope", "timed_out", "harness_error"}


def _tokens(usage: Any) -> tuple[int, int, int | None] | None:
    if usage is None:
        return None
    if not isinstance(usage, Mapping):
        raise ValueError("Expected token counts or null usage")
    inputs, outputs = usage.get("input_tokens"), usage.get("output_tokens")
    if type(inputs) is not int or type(outputs) is not int or min(inputs, outputs) < 0:
        raise ValueError("Invalid input or output count")
    if "cached_input_tokens" not in usage:
        return inputs, outputs, None
    cached = usage["cached_input_tokens"]
    if type(cached) is not int or not 0 <= cached <= inputs:
        raise ValueError("Invalid cached input count")
    return inputs, outputs, inputs - cached


def _sensitivity(deltas: dict[int, int], planned: int) -> dict[str, Any]:
    """Only compute totals and single-pair deletions on complete data."""
    result: dict[str, Any] = {
        "lower": sum(value < 0 for value in deltas.values()),
        "same": sum(value == 0 for value in deltas.values()),
        "higher": sum(value > 0 for value in deltas.values()),
        "missing": planned - len(deltas),
        "total_delta": None,
        "leave_one_out": None,
    }
    if len(deltas) == planned:
        total = sum(deltas.values())
        result["total_delta"] = total
        if planned > 1:
            result["leave_one_out"] = {
                "minimum_total": total - max(deltas.values()),
                "maximum_total": total - min(deltas.values()),
                "reversals": sorted(i for i, value in deltas.items() if total * (total - value) < 0),
            }
    return result


def compare(
    attempts: Iterable[Mapping[str, Any]], baseline: str, candidate: str, repetitions: Iterable[int]
) -> dict[str, Any]:
    """Compare two named conditions for one task against a separately supplied schedule.

    Other conditions are ignored. Deltas subtract baseline from candidate.
    The pass range varies only unscored slots over both possible binary outcomes.
    A reversal means that removing just that repetition changes the sign.
    """
    if not all(isinstance(name, str) and name.strip() for name in (baseline, candidate)) or baseline == candidate:
        raise ValueError("Choose distinct named conditions")
    order = list(repetitions)
    if not order or any(type(i) is not int or i < 1 for i in order) or len(order) != len(set(order)):
        raise ValueError("Expected unique positive repetition IDs")
    blocks: dict[int, dict[str, Mapping[str, Any]]] = {i: {} for i in order}
    for row in attempts:
        name = row["condition"]
        if name not in (baseline, candidate):
            continue
        i = row["repetition"]
        if type(i) is not int or i not in blocks or name in blocks[i]:
            raise ValueError("Unexpected or duplicate attempt")
        if row["status"] not in _STATUSES:
            raise ValueError("Unknown attempt status")
        blocks[i][name] = row

    metrics = ("input_tokens", "output_tokens", "uncached_input_tokens")
    deltas: dict[str, dict[int, int]] = {metric: {} for metric in metrics}
    outcomes = {key: 0 for key in ("both_passed", "both_failed", "gain", "regression", "unscored")}
    successes = set()
    minimum = maximum = 0
    for i, block in blocks.items():
        if len(block) != 2:
            raise ValueError("Missing planned attempt")
        left, right = block[baseline], block[candidate]
        pair = left["status"], right["status"]
        # A recorded pass is certain. An unscored attempt can add at most one pass.
        minimum += int(pair[1] == "task_passed") - int(pair[0] != "task_failed")
        maximum += int(pair[1] != "task_failed") - int(pair[0] == "task_passed")
        if any(s not in ("task_passed", "task_failed") for s in pair):
            outcomes["unscored"] += 1
        elif pair[0] == pair[1] == "task_passed":
            outcomes["both_passed"] += 1
            successes.add(i)
        elif pair[0] == pair[1]:
            outcomes["both_failed"] += 1
        else:
            outcomes["gain" if pair[1] == "task_passed" else "regression"] += 1
        a, b = _tokens(left["usage"]), _tokens(right["usage"])
        if a is not None and b is not None:
            for metric, old, new in zip(metrics, a, b, strict=True):
                if old is not None and new is not None:
                    deltas[metric][i] = new - old

    return {
        "baseline": baseline,
        "candidate": candidate,
        "outcomes": outcomes,
        "pass_count_delta": {"planned_pairs": len(order), "minimum": minimum, "maximum": maximum},
        "all_pairs": {key: _sensitivity(values, len(order)) for key, values in deltas.items()},
        "both_passed": {
            key: _sensitivity({i: value for i, value in values.items() if i in successes}, len(successes))
            for key, values in deltas.items()
        }
        if successes
        else None,
    }
