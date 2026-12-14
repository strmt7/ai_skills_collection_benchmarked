"""Verify the SkillRet development comparisons or reproduce the frozen task rankings."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLES = {"pilot": (0, 512), "transfer": (512, 4608)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def measures(mask, count, cutoff):
    """Recover binary relevance metrics from the first 15 rank positions."""
    ranks = [i + 1 for i in range(cutoff) if mask & (1 << i)]
    ideal = sum(1 / math.log2(i + 2) for i in range(min(cutoff, count)))
    return {
        "NDCG": sum(1 / math.log2(rank + 1) for rank in ranks) / ideal,
        "MAP": sum(i / rank for i, rank in enumerate(ranks, 1)) / count,
        "Precision": len(ranks) / cutoff,
        "Recall": len(ranks) / count,
        "Completeness": int(len(ranks) == count),
    }


def contrast(left, right):
    delta = [a - b for a, b in zip(left, right, strict=True)]
    mean = statistics.mean(delta)
    width = 1.96 * statistics.stdev(delta) / math.sqrt(len(delta))
    return {
        "change": round(mean, 6),
        "normal_95": [round(mean - width, 6), round(mean + width, 6)],
        "wins": sum(d > 0 for d in delta),
        "losses": sum(d < 0 for d in delta),
        "ties": delta.count(0),
    }


def verify(name):
    study = json.loads((HERE / f"{name}.json").read_bytes())
    protocol = study["protocol"]
    start, stop = SAMPLES[name]
    require(protocol["groups"] == [start, stop] and protocol["count"] == stop - start, "Invalid cohort")
    methods = sorted(study["reports"])
    candidate = "task" if name == "transfer" else "fusion"
    expected = {"strict", "publisher-full", "publisher-metadata", candidate}
    if name == "pilot":
        expected.update(("body", "clean", "pairs", "pilot"))
    require(set(methods) == expected, "Missing or unexpected comparison")
    with (HERE / f"{name}.tsv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        require(reader.fieldnames == ["query_hash", "relevant", *methods], "Unexpected rank columns")
        rows = list(reader)
    keys = [r["query_hash"] for r in rows]
    require(len(rows) == len(set(keys)) == stop - start, "Missing or repeated query")
    top = {}
    for method in methods:
        scores = {}
        for row in rows:
            count, mask = int(row["relevant"]), int(row[method])
            require(1 <= count <= 3 and 0 <= mask < 2**15 and mask.bit_count() <= count, "Impossible hit mask")
            for cutoff in (5, 10, 15):
                for key, value in measures(mask, count, cutoff).items():
                    scores.setdefault(f"{key}@{cutoff}", []).append(value)
        reported = study["reports"][method]["metrics"]
        require(set(reported) == set(scores), "Incomplete metric family")
        for key, values in scores.items():
            require(abs(statistics.mean(values) - reported[key]) <= 0.00000501, f"Drift in {method} {key}")
        top[method] = scores
    expected_pairs = {
        method: {
            key: contrast(top[candidate][key], top[method][key]) for key in ("NDCG@5", "Recall@5", "Completeness@5")
        }
        for method in methods
        if method != candidate
    }
    require(study["paired"] == expected_pairs, "Inconsistent paired outcomes")
    return protocol, {r["query_hash"]: r for r in rows}


def records(directory, name, protocol):
    source = directory / name / "train.jsonl"
    require(file_digest(source) == protocol["inputs"][name], f"Wrong train file: {name}")
    with source.open("rb") as stream:
        for line in stream:
            yield json.loads(line)


def replay(directory, protocol, evidence):
    """Rerun the production ranker over verified, locally supplied training data."""
    tools = HERE.parents[3] / "tools"
    module = tools / "_package_ranking.py"
    require(file_digest(module) == protocol["method"], "Use the recorded ranker revision")
    sys.path.insert(0, str(tools))
    from _package_ranking import Document, TaskIndex

    groups = {}
    for row in records(directory, "queries", protocol):
        group = row["original_id"]
        if group not in groups or digest(row["id"]) < digest(groups[group]["id"]):
            groups[group] = row
    start, stop = protocol["groups"]
    selected = sorted(groups, key=lambda group: digest("skill-discovery-v1/" + group))[start:stop]
    queries = {groups[g]["id"]: groups[g]["query"] for g in selected}
    require(digest("\n".join(queries)) == protocol["ids_sha256"], "Unexpected query sample")
    del groups
    truth = {key: set() for key in queries}
    for row in records(directory, "qrels", protocol):
        if row["query_id"] in truth:
            require(row["relevance"] == 1, "Expected binary relevance")
            truth[row["query_id"]].add(row["skill_id"])
    index = TaskIndex(
        Document(row["id"], row["name"], row["description"], row["skill_md"] or row["description"])
        for row in records(directory, "skills", protocol)
    )
    for key, query in queries.items():
        row = evidence[digest(key)[:16]]
        found = index.rank(query)[:15]
        mask = sum(1 << i for i, identifier in enumerate(found) if identifier in truth[key])
        require(len(truth[key]) == int(row["relevant"]) and mask == int(row["task"]), "Task ranks changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Local SkillRet data directory with the three train files")
    args = parser.parse_args()
    pilot, first = verify("pilot")
    transfer, second = verify("transfer")
    require(
        pilot["inputs"] == transfer["inputs"] and first.keys().isdisjoint(second), "Overlapping or mismatched samples"
    )
    if args.data:
        replay(args.data, transfer, second)
    print(json.dumps({"pilot": len(first), "transfer": len(second), "ranker_replayed": bool(args.data)}))


if __name__ == "__main__":
    main()
