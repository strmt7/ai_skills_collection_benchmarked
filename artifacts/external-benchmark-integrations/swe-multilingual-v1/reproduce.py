"""Reproduce the Multilingual dataset checks. Never execute task scripts or evaluate a model."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

REVISION = "846e647b9f33c0b51b739d005d13d85493c9af09"
PARQUET = "92abca7cb527b41a9f66d03a26ce441ff7319e3a49f985998fd56be4bb9b08b2"
VERSION = "5.0.2"
WHEEL_SOURCES = "1e5be5d16f15fdf59cc6538d24dd5dbd3a9482143d34e058899d284b872fc906"
RESULT = Path(__file__).with_name("result.json")
IMAGES = RESULT.with_name("linux-amd64.txt")


def fingerprint(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def allocate(identities: list[tuple[str, str, str]]) -> dict[str, list[str]]:
    """Reserve two of every three repositories by rank, without using any task or grader content."""
    repos = {repo for repo, _, _ in identities}
    if not repos or len({key for _, key, _ in identities}) != len(identities):
        raise ValueError("Missing or repeated assignments")
    owners = {}
    groups: dict[str, list[str]] = {"development": [], "holdout": []}
    for rank, repo in enumerate(sorted(repos, key=lambda name: fingerprint([REVISION, name]))):
        owners[repo] = "development" if rank % 3 == 0 else "holdout"
    for repo, key, _ in sorted(identities):
        groups[owners[repo]].append(key)
    return groups


def manifest(tag: dict[str, Any]) -> str:
    """Choose one runnable platform from a public Docker Hub tag, excluding attestations."""
    matches = [
        item
        for item in tag["images"]
        if item["os"] == "linux" and item["architecture"] == "amd64" and not item.get("variant")
    ]
    if (
        tag["name"] != "latest"
        or tag["tag_status"] != "active"
        or len(matches) != 1
        or matches[0]["status"] != "active"
    ):
        raise ValueError("Missing or ambiguous active linux/amd64 image")
    digest = matches[0]["digest"]
    if not isinstance(digest, str) or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        raise ValueError("Invalid manifest digest")
    return digest


def image_bindings(tasks: dict[str, str], lines: list[str], metadata: Path | None) -> str:
    """Bind each task to a digest. The same set of digests under different names is a different study."""
    refs = {line.partition("@")[0]: line for line in lines}
    if len(refs) != len(lines) or len(refs) != len(tasks) or len(set(tasks.values())) != len(tasks):
        raise ValueError("Inconsistent image inventory")
    bindings = {}
    for key, image in tasks.items():
        name, sep, tag = image.partition(":")
        if not sep or tag != "latest" or not re.fullmatch(r"swebench/[a-z0-9][a-z0-9._-]+", name):
            raise ValueError("Unexpected image name")
        reference = refs.get(name, "")
        if not re.fullmatch(re.escape(name) + r"@sha256:[a-f0-9]{64}", reference):
            raise ValueError("Missing or malformed image pin")
        if metadata is not None:
            path = metadata / (name.split("/")[1] + ".json")
            with path.open("rb") as stream:
                body = stream.read(131073)
            if len(body) > 131072 or reference != name + "@" + manifest(json.loads(body)):
                raise ValueError("Tag metadata differs from the snapshot")
        bindings[key] = reference
    return fingerprint(bindings)


def observe(source: Path, metadata: Path | None = None) -> dict[str, Any]:
    """Build the publisher's test specifications and exercise the real status-map grader."""
    with source.open("rb") as stream:
        raw = stream.read(1_875_847)
    if hashlib.sha256(raw).hexdigest() != PARQUET:
        raise ValueError("Unexpected dataset")
    harness = importlib.metadata.distribution("swebench")
    hashes = {
        f.as_posix(): hashlib.sha256(f.locate().read_bytes()).hexdigest()
        for f in harness.files or []
        if f.as_posix().startswith("swebench/") and f.suffix == ".py"
    }
    if harness.version != VERSION or fingerprint(hashes) != WHEEL_SOURCES:
        raise ValueError("Unexpected harness installation")
    os.environ.update(
        PYTHON_DOTENV_DISABLED="1", HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1"
    )
    from swebench.harness.constants import TEST_EXIT_CODE_VAR, EvalType, ResolvedStatus
    from swebench.harness.grading import get_eval_tests_report, get_resolution_status
    from swebench.harness.log_parsers import PARSER_REGISTRY
    from swebench.harness.utils import load_swebench_dataset, make_test_spec

    with tempfile.TemporaryDirectory() as work:
        snapshot = Path(work) / "test.parquet"
        snapshot.write_bytes(raw)
        rows = load_swebench_dataset(str(snapshot))
    ids = [(r["repo"], r["instance_id"], r["base_commit"]) for r in rows]
    if len(ids) != 300 or len({repo for repo, _, _ in ids}) != 41:
        raise ValueError("Incomplete test split")
    groups = allocate(ids)
    partitions = {key: name for name, members in groups.items() for key in members}
    totals: Counter[str] = Counter()
    controls: Counter[str] = Counter()
    coverage: Counter[str] = Counter()
    images = {}
    for row in rows:
        spec = make_test_spec(row)
        images[spec.instance_id] = spec.image
        f2p, p2p = spec.FAIL_TO_PASS, spec.PASS_TO_PASS
        if (
            not f2p
            or len(set(f2p + p2p)) != len(f2p + p2p)
            or not callable(PARSER_REGISTRY.get(spec.log_parser))
            or not any(TEST_EXIT_CODE_VAR in line for line in spec.eval_script_list)
        ):
            raise ValueError("Missing parser, exit code or distinct expected tests")
        totals["specifications"] += 1
        totals["fail_to_pass"] += len(f2p)
        totals["pass_to_pass"] += len(p2p)
        totals["without_regression_cases"] += not p2p
        totals["images_without_digest"] += "@sha256:" not in spec.image
        totals["images_with_latest_tag"] += spec.image.endswith(":latest")
        # Classify reference breadth only after assignment. It never selects or filters a task.
        files = sum(line.startswith("diff --git ") for line in row["patch"].splitlines())
        if not files:
            raise ValueError("Reference patch has no file headers")
        if files > 1:
            coverage[partitions[spec.instance_id]] += 1

        passing = dict.fromkeys(f2p + p2p, "PASSED")
        scenarios = {
            "all_pass": (passing, True),
            "no_results": ({}, False),
            "one_fix_missing": ({k: v for k, v in passing.items() if k != f2p[0]}, False),
            "one_fix_skipped": ({**passing, f2p[0]: "SKIPPED"}, False),
        }
        if p2p:
            scenarios["one_regression"] = ({**passing, p2p[0]: "FAILED"}, False)
            scenarios["one_regression_skipped"] = ({**passing, p2p[0]: "SKIPPED"}, True)
        for label, (statuses, expected) in scenarios.items():
            report = get_eval_tests_report(statuses, row, eval_type=EvalType(spec.eval_type))
            resolved = get_resolution_status(report) == ResolvedStatus.FULL.value
            if resolved != expected:
                raise ValueError("Unexpected native grading result")
            controls[label] += 1
    return {
        "dataset_revision": REVISION,
        "parquet_sha256": PARQUET,
        "harness": VERSION,
        "harness_sources_sha256": WHEEL_SOURCES,
        "identity_sha256": fingerprint(sorted(ids)),
        "task_image_sha256": image_bindings(images, IMAGES.read_text(encoding="ascii").splitlines(), metadata),
        "registered_parsers": len({r["log_parser"] for r in rows}),
        "totals": dict(totals),
        "status_map_controls": dict(controls),
        "groups": {
            name: {
                "assignments_sha256": fingerprint(members),
                "tasks": len(members),
                "repositories": len({repo for repo, key, _ in ids if partitions[key] == name}),
                "multiple_reference_file_headers": coverage[name],
            }
            for name, members in groups.items()
        },
        "executed_tests": False,
        "model_invocations": 0,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parquet", required=True, type=Path)
    parser.add_argument("--hub-metadata", type=Path, help="Also compare saved Docker Hub tag responses")
    parser.add_argument("--check", action="store_true", help="Compare with the published observation")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = observe(args.parquet, args.hub_metadata)
        ok = not args.check or fingerprint(result) == fingerprint(json.loads(RESULT.read_bytes()))
        report = {"ok": ok, "observation": result}
    except (OSError, ValueError, ImportError, LookupError, TypeError):
        report = {"ok": False, "error": "Check the pinned Parquet source and isolated harness environment"}
    print(
        json.dumps(report, indent=2, sort_keys=True) if args.json else ("Verified" if report["ok"] else "Check failed")
    )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
