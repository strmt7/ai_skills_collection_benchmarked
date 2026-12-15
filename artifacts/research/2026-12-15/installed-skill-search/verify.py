"""Replay a grouped SkillRet training comparison of full instructions and metadata only."""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
import statistics
import sys
from pathlib import Path

START, STOP = 4608, 6656
HERE = Path(__file__).resolve().parent
REFERENCE = "artifacts/research/2026-12-14/skillret-discovery"
HEADER = "query_hash\trelevant\tmetadata\tinstructions"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def reference(root):
    folder = root / REFERENCE
    require(
        file_digest(folder / "verify.py") == "d05e70f13a348bf2cb499b49c0bfd3196e695a8ccee716f20da8af9b321f0ecb"
        and file_digest(folder / "transfer.json") == "2b49ba1f54859c5b6d660f9ee2a3f7844811675a3a4719f830bb4366241abddb",
        "Use the recorded SkillRet reference implementation and input bindings",
    )
    return runpy.run_path(str(folder / "verify.py"))


def replay(root, data, ref):
    """Use one representative per group, disjoint from both previous samples."""
    protocol, transfer = ref["verify"]("transfer")
    _, pilot = ref["verify"]("pilot")
    tools = root / "tools"
    require(file_digest(tools / "_package_ranking.py") == protocol["method"], "Wrong ranking implementation")
    sys.path.insert(0, str(tools))
    from _package_ranking import Document, TaskIndex

    groups = {}
    for row in ref["records"](data, "queries", protocol):
        group = row["original_id"]
        if group not in groups or digest(row["id"]) < digest(groups[group]["id"]):
            groups[group] = row
    order = sorted(groups, key=lambda group: digest("skill-discovery-v1/" + group))
    prior = {digest(groups[g]["id"])[:16] for g in order[:START]}
    require(prior == pilot.keys() | transfer.keys(), "Earlier sample selection changed")
    queries = {groups[g]["id"]: groups[g]["query"] for g in order[START:STOP]}
    require(len(queries) == STOP - START, "Incomplete query cohort")
    require(prior.isdisjoint(digest(k)[:16] for k in queries), "Query overlap")
    require(
        {digest(groups[g]["query"]) for g in order[:START]}.isdisjoint(digest(q) for q in queries.values()),
        "Repeated query text",
    )
    del groups
    truth = {key: set() for key in queries}
    for row in ref["records"](data, "qrels", protocol):
        if row["query_id"] in truth:
            require(row["relevance"] == 1, "Expected binary relevance")
            truth[row["query_id"]].add(row["skill_id"])

    def documents(full):
        for skill in ref["records"](data, "skills", protocol):
            body = (skill["skill_md"] or skill["description"]) if full else ""
            yield Document(skill["id"], skill["name"], skill["description"], body)

    hits = {key: [] for key in queries}
    for full in (False, True):
        index = TaskIndex(documents(full))
        for key, query in queries.items():
            ranks = index.rank(query)[:5]
            hits[key].append(sum(1 << i for i, found in enumerate(ranks) if found in truth[key]))
        del index
    lines = [HEADER]
    for key, (short, full) in hits.items():
        lines.append(f"{digest(key)[:16]}\t{len(truth[key])}\t{short}\t{full}")
    return ("\n".join(lines) + "\n").encode()


def summarize(raw, ref):
    """Reconstruct paired metrics without loading skill or query texts."""
    header, *lines = raw.decode("ascii").splitlines()
    require(header == HEADER and len(lines) == STOP - START, "Wrong cohort or columns")
    seen = set()
    scores = {"metadata": {}, "instructions": {}}
    for line in lines:
        identity, count, short, full = line.split("\t")
        require(len(identity) == 16 and identity not in seen and int(count) > 0, "Invalid query")
        seen.add(identity)
        for label, mask in zip(scores, (int(short), int(full)), strict=True):
            require(0 <= mask < 32 and mask.bit_count() <= int(count), "Invalid relevance mask")
            for cutoff in (1, 3, 5):
                metrics = ref["measures"](mask, int(count), cutoff)
                for key in ("NDCG", "Recall", "Completeness"):
                    scores[label].setdefault(f"{key}@{cutoff}", []).append(metrics[key])
    return {
        "groups": [START, STOP],
        "count": len(seen),
        "means": {
            name: {key: round(statistics.mean(values), 6) for key, values in rows.items()}
            for name, rows in scores.items()
        },
        "paired": {
            key: ref["contrast"](scores["instructions"][key], values) for key, values in scores["metadata"].items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Local SkillRet training files under skills, queries and qrels")
    args = parser.parse_args()
    root = HERE.parents[3]
    ref = reference(root)
    raw = (HERE / "hits.tsv").read_bytes()
    require(summarize(raw, ref) == json.loads((HERE / "results.json").read_bytes()), "Summary changed")
    if args.data:
        require(replay(root, args.data, ref) == raw, "Ranking replay differs")
    print(json.dumps({"groups": STOP - START, "replayed": bool(args.data)}))


if __name__ == "__main__":
    main()
