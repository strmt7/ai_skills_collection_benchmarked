"""Audit declared development and holdout task overlap before running trials."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, NoReturn

from _trial_declarations import declared_task_signatures
from _trial_plan import read_plan
from _trial_transcript import strict_json


class HoldoutMismatch(ValueError):
    """The scoring plan does not match the declared holdout population."""


def _overlap_reasons(left: dict[str, Any], right: dict[str, Any]) -> list[str]:
    """Compare two declarations without including task material in the report."""
    reasons = []
    if left["id"] == right["id"]:
        reasons.append("same_task_id")
    if not left["groups"].isdisjoint(right["groups"]):
        reasons.append("shared_declared_group")
    if left["task_signature"] is not None and left["task_signature"] == right["task_signature"]:
        reasons.append("same_declared_task")
    elif left["prompt_signature"] is not None and left["prompt_signature"] == right["prompt_signature"]:
        reasons.append("same_effective_prompt")
    if left["workspace_signature"] is not None and left["workspace_signature"] == right["workspace_signature"]:
        reasons.append("same_declared_workspace")
    a, b = left["input_digests"], right["input_digests"]
    if a <= b or b <= a:
        reasons.append("input_content_subset")
    elif not a.isdisjoint(b):
        reasons.append("shared_input_content")
    return reasons


def _keys(task: dict[str, Any]) -> Iterator[tuple[str, str]]:
    """Every overlap reason requires a shared value in the same field.

    In particular, both record types require nonempty input sets, so even
    a strict subset shares a digest. Missing signatures never match.
    """
    for field in ("id", "task_signature", "prompt_signature", "workspace_signature"):
        if task[field] is not None:
            yield field, task[field]
    for field in ("groups", "input_digests"):
        for value in task[field]:
            yield field, value


def _candidate_pairs(
    left: list[dict[str, Any]],
    holdout: list[dict[str, Any]],
    index: dict[tuple[str, str], list[int]],
    *,
    within: bool,
) -> Iterator[tuple[dict[str, Any], dict[str, Any]]]:
    """Visit each potentially matching pair once in original manifest order."""
    for position, task in enumerate(left):
        candidates: set[int] = set()
        for key in _keys(task):
            matches = index.get(key)
            if matches:
                if within:
                    candidates.update(matches[bisect_right(matches, position) :])
                else:
                    candidates.update(matches)
        for other in sorted(candidates):
            yield task, holdout[other]


def _compare(
    pairs: Iterable[tuple[dict[str, Any], dict[str, Any]]], example_limit: int | None
) -> tuple[int, dict[str, Any] | list[dict[str, Any]]]:
    """Count all matches. Retain identifiers only for the private Python report."""
    examples: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    matches = 0
    for left, right in pairs:
        reasons = _overlap_reasons(left, right)
        if not reasons:
            continue
        matches += 1
        if example_limit is None:
            if left["partition"] == "development":
                examples.append({"development_id": left["id"], "holdout_id": right["id"], "reasons": reasons})
            else:
                examples.append({"holdout_ids": [left["id"], right["id"]], "reasons": reasons})
        else:
            counts.update(reasons)
            if matches <= example_limit:
                examples.append({"manifest_rows": [left["row"], right["row"]], "reasons": reasons})
    if example_limit is None:
        return matches, examples
    return matches, {"matching_pairs": matches, "reason_counts": dict(counts), "examples": examples}


def audit(path: Path, *, example_limit: int | None = None, holdout_plan: Path | None = None) -> dict[str, Any]:
    """Check declared development and holdout partitions for potential overlap.

    Parameters
    ----------
    path : Path
        JSON manifest identifying the pinned protocols and candidate task records.
    example_limit : int or None, optional
        A limit from 0 to 100 returns counts and at most that many row examples per
        comparison group. None returns all matching task IDs for private review.

    holdout_plan : Path or None, optional
        Require exactly the declared holdout IDs and pinned protocol hashes in
        this multi-task plan. No trial outcomes are read.

    Returns
    -------
    dict
        Manifest SHA-256, partition counts, review status, potential overlaps and limits.

    Raises
    ------
    ValueError
        If the manifest or its declared input identities are invalid.
    OSError
        If the manifest or a required task definition cannot be read.
    """
    if example_limit is not None and (type(example_limit) is not int or not 0 <= example_limit <= 100):
        raise ValueError("Example limit must be an integer from 0 to 100")
    raw = path.read_bytes()
    manifest = strict_json(raw.decode("utf-8"))
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"schema_version", "tasks"}
        or type(manifest["schema_version"]) is not int
        or manifest["schema_version"] not in {1, 2}
        or not isinstance(manifest["tasks"], list)
        or not manifest["tasks"]
    ):
        raise ValueError("Invalid partition manifest")
    tasks = []
    expected: set[tuple[str, str]] = set()
    identities: set[tuple[str, str]] = set()
    for row, entry in enumerate(manifest["tasks"], start=1):
        if not isinstance(entry, dict):
            raise ValueError("Invalid partition task")
        kind = entry.get("kind") if manifest["schema_version"] == 2 else "protocol"
        shared = {"id", "partition", "groups"} | ({"kind"} if manifest["schema_version"] == 2 else set())
        fields = {"protocol", "protocol_sha256"} if kind == "protocol" else {"source_record", "source_record_sha256"}
        if kind not in {"protocol", "candidate"} or set(entry) != shared | fields:
            raise ValueError("Invalid partition task")
        if any(not isinstance(entry[key], str) or not entry[key].strip() for key in ("id", "partition")):
            raise ValueError("Task ID and partition must be nonempty strings")
        if entry["partition"] not in {"development", "holdout"}:
            raise ValueError("Partition must be development or holdout")
        groups = entry["groups"]
        if (
            not isinstance(groups, list)
            or not groups
            or any(not isinstance(group, str) or not group.strip() or group != group.strip() for group in groups)
            or len(set(groups)) != len(groups)
        ):
            raise ValueError("Each task needs unique nonempty source groups")
        identity = (entry["partition"], entry["id"])
        if identity in identities:
            raise ValueError("Duplicate task ID within partition")
        identities.add(identity)
        record_key = "protocol" if kind == "protocol" else "source_record"
        record_path = entry[record_key]
        if not isinstance(record_path, str) or not record_path.strip():
            raise ValueError("Task record path must be a nonempty string")
        record_raw = (path.parent / record_path).read_bytes()
        digest = hashlib.sha256(record_raw).hexdigest()
        if entry[f"{record_key}_sha256"] != digest:
            raise ValueError(f"{record_key.replace('_', ' ').capitalize()} digest mismatch")
        record = strict_json(record_raw.decode("utf-8"))
        if not isinstance(record, dict):
            raise ValueError("Invalid task record")
        prompt_signature: str | None = None
        task_signature: str | None = None
        workspace_signature: str | None = None
        if kind == "protocol":
            if not isinstance(record.get("task"), dict):
                raise ValueError("Invalid task protocol")
            if record["task"].get("id") != entry["id"] or record["task"].get("partition") != entry["partition"]:
                raise ValueError("Protocol task identity or partition differs from manifest")
            task_signature, workspace_signature = declared_task_signatures(record)
            prompt = record["prompt_template"].replace("<TASK_BRIEF>", record["task"]["brief"])
            prompt_signature = hashlib.sha256(prompt.replace("\r\n", "\n").encode("utf-8")).hexdigest()
            inputs = set(record["input_sha256"].values())
        else:
            if entry["partition"] != "development":
                raise ValueError("Unfrozen candidates must be development tasks")
            repo = record.get("repository")
            commit = record.get("source_commit", record.get("commit"))
            source = record.get("source_file", record.get("path"))
            source_hash = record.get("source_sha256", record.get("sha256"))
            if (
                not isinstance(repo, str)
                or not re.fullmatch(r"[^/\s]+/[^/\s]+", repo)
                or not isinstance(commit, str)
                or not re.fullmatch(r"[0-9a-f]{40}", commit)
                or not isinstance(source, str)
                or not source.strip()
                or not isinstance(source_hash, str)
                or not re.fullmatch(r"[0-9a-f]{64}", source_hash)
            ):
                raise ValueError("Candidate source record lacks pinned source identity")
            inputs = {source_hash}
        if entry["partition"] == "holdout":
            expected.add((entry["id"], digest))
        tasks.append(
            {
                "row": row,
                "id": entry["id"],
                "partition": entry["partition"],
                "kind": kind,
                "groups": set(groups),
                "prompt_signature": prompt_signature,
                "task_signature": task_signature,
                "workspace_signature": workspace_signature,
                "input_digests": inputs,
            }
        )
    binding = {}
    if holdout_plan is not None:
        plan_hash, records = read_plan(holdout_plan)
        planned = {(item["id"], item["protocol_sha256"]) for item, _ in records}
        if planned != expected:
            raise HoldoutMismatch("Plan must include exactly the declared holdout protocols")
        if hashlib.sha256(holdout_plan.read_bytes()).hexdigest() != plan_hash:
            raise ValueError("Multi-task plan changed during verification")
        binding["plan_sha256"] = plan_hash
    if path.read_bytes() != raw:
        raise ValueError("Partition manifest changed during verification")
    development = [task for task in tasks if task["partition"] == "development"]
    holdout = [task for task in tasks if task["partition"] == "holdout"]
    index: dict[tuple[str, str], list[int]] = defaultdict(list)
    for position, task in enumerate(holdout):
        for key in _keys(task):
            index[key].append(position)
    cross_count, overlaps = _compare(_candidate_pairs(development, holdout, index, within=False), example_limit)
    internal_count, within_holdout = _compare(_candidate_pairs(holdout, holdout, index, within=True), example_limit)
    status = "overlap" if cross_count or internal_count else "review_required"
    if not development or not holdout:
        status = "incomplete"
    return {
        **binding,
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "development_tasks": len(development),
        "development_candidates": sum(task["kind"] == "candidate" for task in development),
        "holdout_tasks": len(holdout),
        "status": status,
        "potential_overlaps": overlaps,
        "within_holdout_overlaps": within_holdout,
        "limitations": [
            "Group membership is declared, not independently verified; undeclared or semantic overlap may be missed.",
            "Shared prompts or files can be ordinary templates or dependencies. Review matches before drawing conclusions.",
            "This audit cannot establish holdout secrecy, prior model exposure, independence, or benchmark superiority.",
        ],
    }


class _AuditParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        """Avoid echoing paths or other private arguments into logs."""
        super().error("Expected --manifest PATH with optional --holdout-plan PATH and --example-limit 0..100")


def build_parser() -> argparse.ArgumentParser:
    """Build the partition audit command parser.

    Returns
    -------
    argparse.ArgumentParser
        Parser requiring the partition manifest path.
    """
    parser = _AuditParser(prog="audit_trial_partitions.py", description=__doc__, allow_abbrev=False)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument(
        "--holdout-plan",
        type=Path,
        help="Verify the exact holdout set and report the plan digest without reading results.",
    )
    parser.add_argument(
        "--example-limit",
        type=int,
        default=0,
        metavar="N",
        help="Show the first N matching row pairs per group (0 to 100, default 0). Counts always cover every pair.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Report declared partition overlap, counts and limitations as JSON.

    Parameters
    ----------
    argv : list of str or None, optional
        Arguments excluding the executable name. ``None`` uses the process arguments.

    Returns
    -------
    int
        Zero once the audit returns a result, including overlap or incomplete
        statuses. One if the manifest or its inputs cannot be audited.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if not 0 <= args.example_limit <= 100:
        parser.error("Invalid example limit")
    try:
        result = audit(args.manifest, example_limit=args.example_limit, holdout_plan=args.holdout_plan)
    except HoldoutMismatch:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "Check the plan against all holdout IDs and protocol hashes, excluding development tasks",
                }
            )
        )
        return 1
    except OSError:
        print(json.dumps({"ok": False, "error": "Cannot read the manifest or a referenced task record"}))
        return 1
    except (ValueError, TypeError, KeyError, RecursionError):
        print(json.dumps({"ok": False, "error": "Invalid manifest, task declaration or record digest"}))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
