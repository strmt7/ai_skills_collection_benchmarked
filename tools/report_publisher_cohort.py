"""Report the frozen publisher task schedule and its recorded execution preflight."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from _trial_collection_policy import BOUNDS
from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
SELECTION = ROOT / "benchmarks/agent-effectiveness/development/swe-skills-pilot-v1/selection.json"
PREFLIGHT = ROOT / "artifacts/research/2026-11-13/cohort-execution-preflight/matrix.json"
TOPOLOGY = ROOT / "artifacts/research/2026-12-01/publisher-cohort-status/source-topology.json"
GIT_MODES = frozenset({"040000", "100644", "100755", "120000", "160000"})
GIT_OBJECT_ID = re.compile(r"[0-9a-f]{40}")


def task_records(records: Any) -> dict[str, dict[str, Any]]:
    """Index a nonempty array of publisher task records.

    Parameters
    ----------
    records : Any
        Decoded JSON array whose objects carry distinct task IDs.

    Returns
    -------
    dict[str, dict[str, Any]]
        Input records keyed by task ID in their original order.

    Raises
    ------
    ValueError
        If the array is empty or a record ID is absent or duplicated.
    """
    if not isinstance(records, list) or not records:
        raise ValueError("Expected a nonempty list of task records")
    result = {}
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("task_id"), str) or not record["task_id"]:
            raise ValueError("Every task record requires an ID")
        if record["task_id"] in result:
            raise ValueError(f"Duplicate task ID: {record['task_id']}")
        result[record["task_id"]] = record
    return result


def _reviewed_digest(path: Path, raw: bytes, label: str) -> str:
    """Bind alternate input locations to the same reviewed snapshot."""
    review = strict_json(path.with_name("review.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(raw).hexdigest()
    if digest != review["artifacts"][path.name]:
        raise ValueError(f"Input differs from reviewed {label}")
    return digest


def verify_declarations(skills: list[dict[str, Any]], tasks: list[dict[str, Any]]) -> None:
    """Compare each selected task with the publisher's environment and ordered grading stages.

    Parameters
    ----------
    skills : list of dict
        Skill declarations from the verified publisher configuration.
    tasks : list of dict
        Frozen preflight records for the selected tasks.

    Raises
    ------
    ValueError
        A declaration is ambiguous, unsupported or differs from the preflight.
    KeyError
        A selected skill or required field is missing.
    """
    by_id = {skill["id"]: skill for skill in skills}
    if len(by_id) != len(skills):
        raise ValueError("Publisher configuration contains duplicate skill identifiers")
    for task in tasks:
        skill = by_id[task["skill_id"]]
        repo = skill["repo"]
        env = skill["environment"]
        if env["build_context"] != "" or env["build_args"] != {}:
            raise ValueError("Publisher build overrides are not represented in this preflight")
        if any(type(stage["enabled"]) is not bool for stage in env["evaluation"]):
            raise ValueError("Publisher evaluator enabled flags must be boolean")
        expected = {
            "source_repository": repo["url"].removeprefix("https://github.com/").lower(),
            "source_commit": repo["commit"],
            "source_sparse_checkout": repo["sparse_checkout"],
            "publisher_task_type": skill["type"],
            "publisher_image_reference": env["base_image"],
            "publisher_dockerfile_override": env["dockerfile"],
            "enabled_evaluators": [stage for stage in env["evaluation"] if stage["enabled"] is True],
            **{"publisher_" + key: env[key] for key in ("env_vars", "setup_commands", "pre_process", "limits")},
        }
        for field, value in expected.items():
            # JSON distinguishes true, 1 and 1.0, unlike Python's equality operator.
            if json.dumps(task[field], sort_keys=True) != json.dumps(value, sort_keys=True):
                raise ValueError(f"Publisher declaration differs for {task['task_id']} at {field}")


def _planned_order(tasks: list[dict[str, Any]], conditions: list[str]) -> dict[str, Any]:
    """Count positions and pairwise precedence within each validated schedule."""
    groups: dict[tuple[tuple[str, str], ...], list[list[str]]] = {}
    orders = []
    for task in tasks:
        stages = tuple((stage["level"], stage["method"]) for stage in task["ordered_evaluators"])
        order = [slot["condition"] for slot in task["scheduled_slots"]]
        groups.setdefault(stages, []).append(order)
        orders.append(order)

    def counts(rows: list[list[str]]) -> dict[str, Any]:
        positions = {name: [0] * len(conditions) for name in conditions}
        earlier = {name: dict.fromkeys((other for other in conditions if other != name), 0) for name in conditions}
        for row in rows:
            for index, name in enumerate(row):
                positions[name][index] += 1
                for later in row[index + 1 :]:
                    earlier[name][later] += 1
        return {"tasks": len(rows), "position_counts": positions, "earlier_than": earlier}

    return {
        "overall": counts(orders),
        "by_evaluators": [
            {"ordered_evaluators": [{"level": level, "method": method} for level, method in stages], **counts(rows)}
            for stages, rows in groups.items()
        ],
    }


def report(
    selection_path: Path = SELECTION,
    preflight_path: Path = PREFLIGHT,
    topology_path: Path = TOPOLOGY,
    *,
    publisher_config: Path | None = None,
) -> dict[str, Any]:
    """Assemble the source-bound schedule and recorded preflight report.

    Parameters
    ----------
    selection_path : Path
        Frozen task selection and planned condition order.
    preflight_path : Path
        Recorded task admissions and evaluator declarations for that selection.
    topology_path : Path
        Pinned source-tree inventory for the selected tasks.
    publisher_config : Path, optional
        Exact publisher YAML for independent replay of the selected declarations.

    Returns
    -------
    dict[str, Any]
        Bound artifact digests, counts, and task records in frozen order.

    Raises
    ------
    OSError
        If an input file cannot be read.
    ValueError
        If an input is invalid or its identity or counts differ.
    KeyError
        If an expected input field is missing.
    """
    selection_raw = selection_path.read_bytes()
    preflight_raw = preflight_path.read_bytes()
    topology_raw = topology_path.read_bytes()
    selection = strict_json(selection_raw.decode("utf-8"))
    preflight = strict_json(preflight_raw.decode("utf-8"))
    topology = strict_json(topology_raw.decode("utf-8"))
    if (
        not isinstance(selection, dict)
        or type(selection.get("schema_version")) is not int
        or selection["schema_version"] != 1
        or not isinstance(preflight, dict)
    ):
        raise ValueError("Expected a v1 frozen selection and publisher preflight")
    publisher_revision = selection.get("source_commit")
    if not isinstance(publisher_revision, str) or GIT_OBJECT_ID.fullmatch(publisher_revision) is None:
        raise ValueError("Invalid frozen publisher revision")
    selection_digest = hashlib.sha256(selection_raw).hexdigest()
    if preflight["selection_sha256"] != selection_digest or preflight["benchmark_source_commit"] != publisher_revision:
        raise ValueError("Publisher preflight differs from the frozen selection identity")
    config_digest = preflight.get("config_sha256")
    if not isinstance(config_digest, str) or re.fullmatch(r"[0-9a-f]{64}", config_digest) is None:
        raise ValueError("Invalid publisher configuration digest")
    counted_attempts = preflight.get("counted_attempts")
    if type(counted_attempts) is not int or counted_attempts < 0:
        raise ValueError("Invalid recorded attempt count")
    if (
        not isinstance(topology, dict)
        or type(topology.get("schema_version")) is not int
        or topology["schema_version"] != 1
        or topology.get("selection_sha256") != selection_digest
        or topology.get("publisher_revision") != publisher_revision
    ):
        raise ValueError("Source topology differs from the frozen selection identity")
    conditions = selection["conditions"]
    if (
        not isinstance(conditions, list)
        or not conditions
        or any(not isinstance(condition, str) or not condition for condition in conditions)
        or len(set(conditions)) != len(conditions)
    ):
        raise ValueError("Frozen conditions must be distinct names")
    selected = task_records(selection["selected"])
    reviewed = task_records(preflight["tasks"])
    projects = task_records(topology["projects"])
    planned_tasks = selection.get("planned_tasks")
    if selected.keys() != reviewed.keys() or type(planned_tasks) is not int or len(selected) != planned_tasks:
        raise ValueError("Publisher preflight task inventory differs from the frozen selection")
    if selected.keys() != projects.keys():
        raise ValueError("Source topology task inventory differs from the frozen selection")

    tasks = []
    for task_id, task in selected.items():
        observation = reviewed[task_id]
        order = task["condition_order"]
        source_commit = task.get("source_commit")
        if (
            any(
                not isinstance(value, str) or not value.strip()
                for value in (task.get("skill_id"), task.get("repository"))
            )
            or not isinstance(source_commit, str)
            or GIT_OBJECT_ID.fullmatch(source_commit) is None
        ):
            raise ValueError(f"Invalid frozen publisher task identity: {task_id}")
        if (
            not isinstance(order, list)
            or len(order) != len(conditions)
            or any(not isinstance(condition, str) for condition in order)
            or set(order) != set(conditions)
            or any(task[name] != observation[name] for name in ("skill_id", "source_commit", "condition_order"))
            or task["repository"] != observation["source_repository"]
        ):
            raise ValueError(f"Publisher preflight task identity or order differs: {task_id}")
        stages = observation["enabled_evaluators"]
        if (
            not isinstance(stages, list)
            or not stages
            or any(
                not isinstance(stage, dict)
                or stage.get("enabled") is not True
                or any(not isinstance(stage.get(key), str) or not stage[key] for key in ("level", "method"))
                for stage in stages
            )
        ):
            raise ValueError(f"Invalid publisher evaluator declarations: {task_id}")
        admitted = observation["common_execution_admitted"]
        if type(admitted) is not bool:
            raise ValueError(f"Invalid recorded admission status: {task_id}")
        image_reference = observation.get("publisher_image_reference")
        if not isinstance(image_reference, str):
            raise ValueError(f"Invalid publisher image reference: {task_id}")
        sparse_checkout = observation.get("source_sparse_checkout")
        if not isinstance(sparse_checkout, list) or any(
            not isinstance(path, str) or not path for path in sparse_checkout
        ):
            raise ValueError(f"Invalid recorded sparse checkout paths: {task_id}")
        project = projects[task_id]
        modes = project["modes"]
        entries = project.get("entries")
        if (
            project.get("complete") is not True
            or project["source_repository"] != task["repository"]
            or project["source_commit"] != task["source_commit"]
            or project["source_sparse_checkout"] != sparse_checkout
            or not isinstance(project["tree"], str)
            or GIT_OBJECT_ID.fullmatch(project["tree"]) is None
            or not isinstance(modes, dict)
            or not modes
            or not modes.keys() <= GIT_MODES
            or any(type(value) is not int or value < 1 for value in modes.values())
            or type(entries) is not int
            or sum(modes.values()) != entries
        ):
            raise ValueError(f"Source topology differs from the pinned project: {task_id}")
        tasks.append(
            {
                "task_id": task_id,
                "skill_id": task["skill_id"],
                "repository": task["repository"],
                "source_commit": task["source_commit"],
                "source_tree": project["tree"],
                "source_modes": modes,
                "tracked_leaves": entries - modes.get("040000", 0),
                "publisher_image_reference": image_reference,
                "common_execution_admitted_in_preflight": admitted,
                "ordered_evaluators": [{key: stage[key] for key in ("level", "method")} for stage in stages],
                "scheduled_slots": [
                    {"position": position, "condition": condition} for position, condition in enumerate(order, 1)
                ],
            }
        )
    attempts = sum(len(task["scheduled_slots"]) for task in tasks)
    planned_attempts = selection.get("planned_attempts")
    if type(planned_attempts) is not int or attempts != planned_attempts:
        raise ValueError("Publisher schedule differs from the frozen attempt count")
    if counted_attempts > attempts:
        raise ValueError("Recorded attempts exceed the frozen publisher schedule")
    preflight_digest = _reviewed_digest(PREFLIGHT, preflight_raw, "publisher preflight")
    topology_digest = _reviewed_digest(TOPOLOGY, topology_raw, "source topology")
    if publisher_config is not None:
        import yaml

        raw = publisher_config.read_bytes()
        if hashlib.sha256(raw).hexdigest() != config_digest:
            raise ValueError("Publisher configuration digest differs from the preflight")
        verify_declarations(yaml.safe_load(raw)["skills"], preflight["tasks"])
    return {
        "schema_version": 1,
        **({"publisher_declarations_verified": True} if publisher_config is not None else {}),
        "scope": "Recorded publisher preflight and frozen schedule",
        "selection_sha256": selection_digest,
        "preflight_sha256": preflight_digest,
        "topology_sha256": topology_digest,
        "publisher_revision": publisher_revision,
        "publisher_config_sha256": config_digest,
        "planned_tasks": len(tasks),
        "planned_slots": attempts,
        "planned_order": _planned_order(tasks, conditions),
        "tasks_admitted_in_preflight": sum(task["common_execution_admitted_in_preflight"] for task in tasks),
        "counted_attempts_in_preflight": counted_attempts,
        "capture_file_ceiling": BOUNDS["max_files"],
        "source_trees_over_capture_file_ceiling": [
            task["task_id"] for task in tasks if task["tracked_leaves"] > BOUNDS["max_files"]
        ],
        "tasks": tasks,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``report_publisher_cohort.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", type=Path, default=SELECTION)
    parser.add_argument("--preflight", type=Path, default=PREFLIGHT)
    parser.add_argument(
        "--publisher-config", type=Path, help="Replay the original benchmark_config.yaml against the frozen preflight"
    )
    parser.add_argument("--topology", type=Path, default=TOPOLOGY)
    parser.add_argument("--json", action="store_true", help="Print source bindings and every scheduled slot.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print the publisher report in text or JSON form.

    Parameters
    ----------
    argv : list[str] or None
        CLI arguments, defaulting to the process arguments.

    Returns
    -------
    int
        Zero if reporting succeeds, or one for invalid or unreadable inputs.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = report(args.selection, args.preflight, args.topology, publisher_config=args.publisher_config)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"error": str(error)}) if args.json else str(error))
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    if result.get("publisher_declarations_verified"):
        print("Verified selected publisher environments and ordered evaluators against the original configuration")
    print(f"{result['planned_tasks']} frozen tasks and {result['planned_slots']} scheduled slots")
    for group in result["planned_order"]["by_evaluators"]:
        sequence = " -> ".join(stage["method"] for stage in group["ordered_evaluators"])
        positions = ", ".join(f"{key}={'/'.join(map(str, row))}" for key, row in group["position_counts"].items())
        print(f"Planned counts by position ({sequence}): {positions}")
    print(
        f"Recorded preflight admitted {result['tasks_admitted_in_preflight']} tasks and counted {result['counted_attempts_in_preflight']} attempts"
    )
    for task in result["tasks"]:
        stages = ", ".join(stage["method"] for stage in task["ordered_evaluators"])
        status = "admitted" if task["common_execution_admitted_in_preflight"] else "open"
        modes = task["source_modes"]
        print(
            f"{task['task_id']}  {stages}  [{status}]  {modes.get('100755', 0)} executables, {modes.get('120000', 0)} links"
        )
    if result["source_trees_over_capture_file_ceiling"]:
        names = ", ".join(task_id.rsplit("/", 1)[-1] for task_id in result["source_trees_over_capture_file_ceiling"])
        print(f"Tracked leaves exceed the {result['capture_file_ceiling']:,}-file capture ceiling in {names}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
