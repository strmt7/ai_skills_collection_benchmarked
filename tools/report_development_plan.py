"""Summarize the development work order and its open prerequisites."""

from __future__ import annotations

import argparse
import json
import math
from collections import deque
from fractions import Fraction
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any

from _confirmation import coverage
from _paired_interval import MAX_PAIRED_TASKS
from _trial_summary import fraction
from _trial_transcript import strict_json
from analyze_paired_task_outcomes import exact_p_value, paired_difference_interval

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "data/development_plan.json"
STATES = {"complete", "active", "pending", "held"}


def _add_uncertainty(breadth: dict[str, Any]) -> None:
    """Describe the entire reviewed family only after one deployment meets both coverage floors."""
    if not breadth["breadth_met"]:
        return
    results = breadth["results"]
    size = len(results)
    if size > 1000 or any(row["measured_pairs"] > MAX_PAIRED_TASKS for row in results):
        breadth["uncertainty"] = {"status": "outside_method_limits"}
        return
    alpha = Fraction(1, 20)
    breadth["uncertainty"] = {
        "status": "diagnostic_only",
        "assumption": "Independent task pairs with common outcome probabilities within each plan",
        "comparisons": size,
        "family_alpha": fraction(alpha),
        "test": "Two-sided exact McNemar with Bonferroni adjustment across reviewed plans",
        "interval": "Bonferroni combination of four one-sided exact binomial bounds per plan",
    }
    for row in results:
        wins, losses = row["wins"], row["losses"]
        raw = exact_p_value(wins, losses, "two-sided")
        low, high = paired_difference_interval(wins, losses, row["measured_pairs"], alpha, size)
        row["exact_p_value"] = fraction(raw)
        row["adjusted_p_value"] = fraction(min(Fraction(1), raw * size))
        # Display percentage points to two decimals. Never round a bound inward.
        row["simultaneous_interval_pp"] = [math.floor(low * 10000) / 100, math.ceil(high * 10000) / 100]


def summarize(plan: object, task_id: str | None = None, *, blocking: bool = False) -> dict[str, Any]:
    """Validate the work order and describe its prerequisites.

    Parameters
    ----------
    plan : object
        Decoded version 1 work order with requirement descriptions and tasks.
    task_id : str or None
        Optional exact task identifier. None selects all tasks in plan order.
    blocking : bool, default=False
        Include one shortest path to each incomplete prerequisite of the
        selected task. Equal-length paths follow the work order's dependency
        order. Also group open prerequisites whose own dependencies are
        complete, keeping explicit holds separate from available work.

    Returns
    -------
    dict
        Schema version, overall state, release hold, and selected tasks with
        their direct prerequisites and independent requirement lists.

    Raises
    ------
    ValueError
        If the work order or direct selection arguments are invalid, the
        task is absent, or blocking paths were requested without a task.
    """
    if task_id is not None and (not isinstance(task_id, str) or not task_id.strip()):
        raise ValueError("Task identifier must be nonempty text")
    if type(blocking) is not bool:
        raise ValueError("Blocking path selection must be boolean")
    if not isinstance(plan, dict) or type(plan.get("schema_version")) is not int or plan["schema_version"] != 1:
        raise ValueError("Expected a version 1 development work order")
    requirements, tasks = plan.get("requirements"), plan.get("tasks")
    if (
        not isinstance(requirements, dict)
        or not requirements
        or any(not isinstance(item, str) or not item.strip() for pair in requirements.items() for item in pair)
    ):
        raise ValueError("Expected requirement identifiers and descriptions")
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("Expected a nonempty development task list")
    objective = plan.get("objective_status")
    if not isinstance(objective, str) or not objective.strip():
        raise ValueError("Expected an overall objective status")
    release_hold = plan.get("release_hold")
    if not isinstance(release_hold, bool):
        raise ValueError("Expected a boolean release hold")

    by_id: dict[str, dict[str, Any]] = {}
    assigned: set[str] = set()
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("Expected a development task object")
        name, title, status = (task.get(field) for field in ("id", "title", "status"))
        if not isinstance(name, str) or not name.strip() or name in by_id:
            raise ValueError(f"Invalid or duplicate task identifier: {name!r}")
        if not isinstance(title, str) or not title.strip() or not isinstance(status, str) or status not in STATES:
            raise ValueError(f"Invalid title or status for {name}")
        if not isinstance(task.get("next_action", ""), str):
            raise ValueError(f"Invalid next action for {name}")
        for field in ("depends_on", "requirements"):
            refs = task.get(field)
            if not isinstance(refs, list) or any(not isinstance(ref, str) or not ref.strip() for ref in refs):
                raise ValueError(f"Expected a list of identifiers for {name} {field}")
            if len(set(refs)) != len(refs):
                raise ValueError(f"Duplicate identifiers for {name} {field}")
        unknown = set(task["requirements"]) - requirements.keys()
        if unknown:
            raise ValueError(f"Unknown requirements for {name}: {', '.join(sorted(unknown))}")
        assigned.update(task["requirements"])
        by_id[name] = task

    graph = {name: task["depends_on"] for name, task in by_id.items()}
    for name, dependencies in graph.items():
        unknown = set(dependencies) - by_id.keys()
        if unknown:
            raise ValueError(f"Unknown prerequisites for {name}: {', '.join(sorted(unknown))}")
    try:
        tuple(TopologicalSorter(graph).static_order())
    except CycleError as error:
        raise ValueError("Development task prerequisites contain a cycle") from error
    unassigned = requirements.keys() - assigned
    if unassigned:
        raise ValueError(f"Unassigned requirements: {', '.join(sorted(unassigned))}")
    for name, task in by_id.items():
        if task["status"] == "complete" and any(by_id[ref]["status"] != "complete" for ref in graph[name]):
            raise ValueError(f"Completed task {name} still has open prerequisites")
    if task_id is not None and task_id not in by_id:
        raise ValueError(f"Unknown development task: {task_id}")
    selected = by_id if task_id is None else {task_id: by_id[task_id]}
    result = {
        "schema_version": 1,
        "objective_status": objective,
        "release_hold": release_hold,
        "tasks": [
            {
                "id": name,
                "title": task["title"],
                "status": task["status"],
                "depends_on": [{"id": ref, "status": by_id[ref]["status"]} for ref in graph[name]],
                "requirements": list(task["requirements"]),
                "next_action": task.get("next_action", ""),
            }
            for name, task in selected.items()
        ],
    }
    if "P6" in by_id or "P11" in by_id:
        breadth = coverage()
        if not breadth["breadth_met"] and any(by_id.get(k, {}).get("status") == "complete" for k in ("P6", "P11")):
            raise ValueError("Final publisher benchmark coverage is insufficient")
        if task_id in (None, "P6", "P11"):
            _add_uncertainty(breadth)
            result["confirmation"] = breadth
    if blocking:
        if task_id is None:
            raise ValueError("Select one task to show its blocking paths")
        paths = _blocking_paths(graph, by_id, task_id)
        result["blocking_paths"] = paths
        open_ids = {row["path"][-1] for row in paths}
        result["available_prerequisites"] = [
            name
            for name in by_id
            if name in open_ids and by_id[name]["status"] != "held" and open_ids.isdisjoint(graph[name])
        ]
        result["held_prerequisites"] = [name for name in by_id if name in open_ids and by_id[name]["status"] == "held"]
    return result


def _blocking_paths(
    graph: dict[str, list[str]], by_id: dict[str, dict[str, Any]], task_id: str
) -> list[dict[str, Any]]:
    """Find one shortest route to each incomplete prerequisite.

    Parameters
    ----------
    graph : dict of str to list of str
        Validated task dependencies in work-order order.
    by_id : dict
        Validated task records keyed by identifier.
    task_id : str
        Task at the start of each route.

    Returns
    -------
    list of dict
        Ordered routes and the status of each route's final task.
    """
    pending: deque[tuple[str, ...]] = deque([(task_id,)])
    visited = {task_id}
    result = []
    while pending:
        path = pending.popleft()
        for dependency in graph[path[-1]]:
            status = by_id[dependency]["status"]
            if status == "complete" or dependency in visited:
                continue
            visited.add(dependency)
            route = (*path, dependency)
            pending.append(route)
            result.append({"path": list(route), "status": status})
    return result


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``report_development_plan.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=PLAN, help="Development work-order JSON")
    parser.add_argument("--task", help="Limit output to one task identifier")
    parser.add_argument("--blocking", action="store_true", help="Show shortest incomplete paths for the selected task")
    parser.add_argument("--json", action="store_true", help="Emit a JSON report")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print the validated work order or one task and its prerequisites.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process
        argument list.

    Returns
    -------
    int
        Zero for a valid work order and one for invalid or unreadable input.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        report = summarize(strict_json(args.plan.read_bytes()), args.task, blocking=args.blocking)
    except (OSError, ValueError) as error:
        print(json.dumps({"errors": [str(error)]}) if args.json else str(error))
        return 1
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        if report["release_hold"]:
            print("Release publication is held.")
        if breadth := report.get("confirmation"):
            print(
                f"Final paired tasks {breadth['distinct_tasks']:,}/{breadth['minimum_tasks']:,} · "
                f"publisher benchmarks {len(breadth['benchmarks'])}/{breadth['minimum_benchmarks']} · "
                f"pending studies {breadth['pending_studies']}"
            )
            if breadth["distinct_profiles"] > 1:
                print(
                    f"  Mixed deployments. Coverage cannot combine {breadth['distinct_profiles']} model/settings profiles."
                )
            if summary := breadth.get("uncertainty"):
                if summary["status"] == "diagnostic_only":
                    print(
                        f"  Diagnostic 95% simultaneous intervals across {summary['comparisons']} plans. {summary['assumption']}."
                    )
                else:
                    print("  Uncertainty unavailable. The comparison family exceeds the supported limits.")
            for result in breadth["results"]:
                rates = result["percent"]
                print(
                    f"  {result['benchmark']} ({result['plan_sha256'][:12]}) · pairs {result['measured_pairs']:,} · "
                    f"default {rates['default']:.2f}% · collection {rates['collection']:.2f}% · "
                    f"{result['delta_pp']:+.2f} pp · wins {result['wins']} · losses {result['losses']} · "
                    f"ties {result['ties']} · both passed {result['both_passed']} · neither {result['neither_passed']}"
                )
                if breadth["distinct_profiles"] > 1:
                    print(f"    Model/settings profile {result['profile_sha256'][:12]}")
                if bounds := result.get("simultaneous_interval_pp"):
                    print(f"    Guided minus default interval [{bounds[0]:+.2f}, {bounds[1]:+.2f}] pp")
        for task in report["tasks"]:
            print(f"{task['id']}  {task['status']}  {task['title']}")
            if pending := [ref for ref in task["depends_on"] if ref["status"] != "complete"]:
                print("  Open prerequisites " + ", ".join(f"{ref['id']} ({ref['status']})" for ref in pending))
            if task["next_action"]:
                print(f"  {task['next_action']}")
        if args.blocking:
            if paths := report["blocking_paths"]:
                available = report["available_prerequisites"]
                print("Prerequisites with dependencies complete (excluding holds)  " + (", ".join(available) or "none"))
                if held := report["held_prerequisites"]:
                    print("Held prerequisites  " + ", ".join(held))
                print("Incomplete prerequisite paths")
                for row in paths:
                    print(f"  {' -> '.join(row['path'])} ({row['status']})")
            else:
                print("All prerequisites complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
