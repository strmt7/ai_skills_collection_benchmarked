"""Audit declared development and holdout task overlap before running trials."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from itertools import combinations
from pathlib import Path
from typing import Any

from _trial_declarations import declared_task_signatures
from _trial_transcript import strict_json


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


def audit(path: Path) -> dict[str, Any]:
    """Check declared development and holdout partitions for potential overlap.

    Parameters
    ----------
    path : Path
        JSON manifest identifying the pinned protocols and candidate task records.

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
    identities: set[tuple[str, str]] = set()
    for entry in manifest["tasks"]:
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
        tasks.append(
            {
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
    if path.read_bytes() != raw:
        raise ValueError("Partition manifest changed during verification")
    development = [task for task in tasks if task["partition"] == "development"]
    holdout = [task for task in tasks if task["partition"] == "holdout"]
    overlaps = [
        {"development_id": left["id"], "holdout_id": right["id"], "reasons": reasons}
        for left in development
        for right in holdout
        if (reasons := _overlap_reasons(left, right))
    ]
    within_holdout = [
        {"holdout_ids": [left["id"], right["id"]], "reasons": reasons}
        for left, right in combinations(holdout, 2)
        if (reasons := _overlap_reasons(left, right))
    ]
    status = "overlap" if overlaps or within_holdout else "review_required"
    if not development or not holdout:
        status = "incomplete"
    return {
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


def build_parser() -> argparse.ArgumentParser:
    """Build the partition audit command parser.

    Returns
    -------
    argparse.ArgumentParser
        Parser requiring the partition manifest path.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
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
    args = build_parser().parse_args(argv)
    try:
        result = audit(args.manifest)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
