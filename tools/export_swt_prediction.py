#!/usr/bin/env python3
"""Export a complete test-only capture as a single SWT-Bench prediction."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from _trial_collection_policy import collection_policy
from _trial_protocol import relative_path
from _trial_transcript import strict_json
from grade_swe_skills_submission import completed_capture
from transfer_benchmark_submission import _inventory, _read_file, plan_handoff

MAX_PATHS = 64
MAX_INPUT = 2 * 1024**2
MAX_PATCH = 4 * 1024**2
TASK_FIELDS = {"instance_id", "model_name_or_path", "baseline_manifest_sha256", "collection_policy", "test_roots"}


def _scope(task: dict[str, Any]) -> tuple[str, ...]:
    if not isinstance(task, dict) or set(task) != TASK_FIELDS:
        raise ValueError("Expected the frozen SWT-Bench prediction task fields")
    for field in ("instance_id", "model_name_or_path"):
        if not isinstance(task[field], str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}", task[field]):
            raise ValueError(f"Invalid prediction {field}")
    roots = task["test_roots"]
    if not isinstance(roots, list) or not roots:
        raise ValueError("Declare the task's test directories before collection")
    return tuple(relative_path(root) + "/" for root in roots)


def _capture_files(tree: Path, manifest: dict[str, Any], names: set[str]) -> dict[str, bytes]:
    """Verify the entire capture, retaining only the patch inputs in memory."""
    _inventory(tree, manifest)
    selected: dict[str, bytes] = {}
    for name, identity in manifest["files"].items():
        raw = _read_file(tree, name, identity)
        if name in names:
            if b"\0" in raw:
                raise ValueError("Binary changes cannot be represented as test source")
            raw.decode("utf-8")
            selected[name] = raw
    return selected


def _patch(git: Path, old: dict[str, bytes], new: dict[str, bytes], scratch: Path) -> bytes:
    """Diff private Git trees and require exact replay with Git's patch reader."""
    environment = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ATTR_NOSYSTEM="1", LC_ALL="C")

    def run(*args: str, data: bytes = b"") -> bytes:
        result = subprocess.run(
            [str(git), "-c", "core.autocrlf=false", "-c", "core.longpaths=true", *args],
            cwd=scratch,
            env=environment,
            input=data,
            capture_output=True,
            timeout=30,
            check=True,
        )
        return result.stdout

    def stage(files: dict[str, bytes]) -> str:
        # Only numeric temporary names reach hash-object. The index receives
        # exact UTF-8 paths, separate from the controller's filesystem.
        run("read-tree", "--empty")
        if files:
            paths = sorted(files)
            for i, name in enumerate(paths):
                (scratch / str(i)).write_bytes(files[name])
            inputs = "".join(f"{i}\n" for i in range(len(paths))).encode()
            blobs = run("hash-object", "-w", "--no-filters", "--stdin-paths", data=inputs).splitlines()
            entries = b"".join(
                b"100644 " + blob + b"\t" + path.encode() + b"\0" for path, blob in zip(paths, blobs, strict=True)
            )
            run("update-index", "-z", "--index-info", data=entries)
        return run("write-tree").decode("ascii").strip()

    run("init", "--quiet", "--template=", "--initial-branch=main", "--object-format=sha1")
    before = stage(old)
    after = stage(new)
    patch = run(
        "diff", "--no-color", "--no-renames", "--no-ext-diff", "--no-textconv", "--full-index", before, after, "--"
    )
    if not 0 < len(patch) <= MAX_PATCH:
        raise ValueError("Empty or oversized prediction patch")
    # The vanilla 1.3.0 reader splits universal lines and drops any block
    # containing the binary marker, even when it occurs in a test literal.
    text = patch.decode("utf-8")
    if "Binary files" in text or re.search(r"[\r\v\f\x1c-\x1e\x85\u2028\u2029]", text) or not text.endswith("\n"):
        raise ValueError("Publisher preprocessing would change the patch")
    # SWT-Bench 1.3.0 extracts directives using this unanchored expression.
    # A diff-like string in a test body must not silently add another path.
    directives = []
    for line in text.split("\n"):
        suffix = line.partition("diff --git a/")[2]
        if " b/" in suffix:
            directives.append(suffix.rpartition(" b/")[2])
    if directives != sorted(new):
        raise ValueError("Publisher test directives differ from the captured files")
    run("read-tree", before)
    run("apply", "--cached", "--whitespace=nowarn", "-", data=patch)
    if run("write-tree").decode("ascii").strip() != after:
        raise ValueError("Patch replay differs from the submitted bytes")
    return patch


def export_prediction(
    task: dict[str, Any], baseline: Path, submission: Path, output: Path, git: Path
) -> dict[str, Any]:
    """Write a new publisher JSON file from two closed native collection directories.

    Parameters
    ----------
    task : dict
        Frozen instance, label, test directories, collection policy and baseline identity.
    baseline, submission : Path
        Collection observations from stopped workspaces on the same controller.
    output : Path
        A new JSON file outside both attempt directories.
    git : Path
        Absolute path to the qualified Git executable.

    Returns
    -------
    dict
        Capture, task and prediction identities for subsequent grading.

    Raises
    ------
    ValueError
        If any change cannot be represented or the frozen inputs disagree.
    OSError
        If the input, executable, staging area or output is unavailable.
    subprocess.SubprocessError
        If Git cannot complete a bounded operation or patch replay.
    """
    roots = _scope(task)
    declaration = json.dumps(task, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    policy = collection_policy(task["collection_policy"])
    if not git.is_absolute() or not git.is_file():
        raise ValueError("Select the qualified absolute Git executable")
    if output.suffix != ".json" or output.exists() or output.is_symlink():
        raise ValueError("Choose a fresh .json prediction file")
    for directory in (baseline, submission):
        if output.resolve().is_relative_to(directory.resolve().parent):
            raise ValueError("Keep predictions outside both attempt directories")
    previous, base = completed_capture(baseline, policy)
    current, submitted = completed_capture(submission, policy)
    plan = plan_handoff(previous, current)
    if plan.delta["baseline_manifest_sha256"] != task["baseline_manifest_sha256"]:
        raise ValueError("Baseline differs from the frozen task")
    names = set(plan.delta["writes"])
    if plan.delta["deletes"] or not 1 <= len(names) <= MAX_PATHS:
        raise ValueError("Expected one to 64 added or modified tests and no deletions")
    if any(not name.startswith(roots) or not re.fullmatch(r"[\w./-]+\.py", name, re.ASCII) for name in names):
        raise ValueError("Every change must be a supported test path under the declared roots")
    size = sum(
        identity["bytes"]
        for capture in (plan.baseline, plan.submission)
        for name, identity in capture["files"].items()
        if name in names
    )
    if size > MAX_INPUT:
        raise ValueError("Combined test inputs exceed 2 MiB")
    old = _capture_files(base, plan.baseline, names)
    new = _capture_files(submitted, plan.submission, names)
    with tempfile.TemporaryDirectory(prefix="swt-prediction-") as scratch:
        patch = _patch(git, old, new, Path(scratch))
    prediction = {
        "instance_id": task["instance_id"],
        "model_name_or_path": task["model_name_or_path"],
        "model_patch": patch.decode("utf-8"),
    }
    payload = (json.dumps([prediction], ensure_ascii=False, indent=2) + "\n").encode()
    stream = output.open("xb")
    try:
        with stream:
            stream.write(payload)
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    return {
        "status": "prediction_exported",
        "canonical_task_sha256": hashlib.sha256(declaration).hexdigest(),
        "instance_id": task["instance_id"],
        "model_name_or_path": task["model_name_or_path"],
        "baseline_manifest_sha256": plan.delta["baseline_manifest_sha256"],
        "submission_manifest_sha256": plan.delta["submission_manifest_sha256"],
        "paths": sorted(names),
        "patch_sha256": hashlib.sha256(patch).hexdigest(),
        "prediction_sha256": hashlib.sha256(payload).hexdigest(),
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the command for exporting one prediction."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("task", "baseline-collection", "submission-collection", "output", "git"):
        parser.add_argument("--" + name, type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Report transport evidence separately from publisher evaluation."""
    args = build_parser().parse_args(argv)
    try:
        task = strict_json(args.task.read_text(encoding="utf-8"))
        result = export_prediction(task, args.baseline_collection, args.submission_collection, args.output, args.git)
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "export_failed", "error": str(error)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
