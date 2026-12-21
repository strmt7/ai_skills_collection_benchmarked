"""Reconcile relevant skill identities across the frozen SKILLRET rankings."""

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.with_name("skillret-test")


def checked(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Different input: {path.name}")
    return raw


def at_cutoff(column, mask, n, cutoff):
    labels = "" if column == "-" else column
    if (
        not 0 <= mask < 2**15
        or not 1 <= n <= 3
        or len(labels) != mask.bit_count()
        or len(set(labels)) != len(labels)
        or not set(labels) <= set("123"[:n])
    ):
        raise ValueError("Invalid identities for the recorded hits")
    positions = [i for i in range(cutoff) if mask & (1 << i)]
    return set(labels[: len(positions)]), sum(1 / math.log2(i + 2) for i in positions)


def compare(rows, cutoff):
    counts = Counter()
    for n, a, b, first, second in rows:
        left, baseline = at_cutoff(first, a, n, cutoff)
        right, candidate = at_cutoff(second, b, n, cutoff)
        counts["both"] += len(left & right)
        counts["neither"] += n - len(left | right)
        counts["bm25_only"] += len(left - right)
        counts["collection_only"] += len(right - left)
        counts["queries_losing_any"] += bool(left - right)
        counts["queries_gaining_any"] += bool(right - left)
        counts["equal_recall_exchange"] += len(left) == len(right) and left != right
        # Both rankings have the same positive ideal DCG for a given query.
        counts["ndcg_gain_with_loss"] += candidate > baseline and bool(left - right)
        counts["wins" if candidate > baseline else "losses" if candidate < baseline else "ties"] += 1
    return counts


def replay(folder, scores, records):
    """Rebuild the two identity sequences from verified rankings and publisher labels."""
    truth = defaultdict(set)
    relative = "data/qrels/test.jsonl"
    for line in checked(folder / relative, scores["inputs"][relative]).splitlines():
        row = json.loads(line)
        key = hashlib.sha256(row["query_id"].encode()).hexdigest()
        truth[key].add(row["skill_id"])
    for index, method in enumerate(("bm25", "collection")):
        raw = checked(folder / f"{method}.json", scores["methods"][method]["sha256"])
        predictions = {hashlib.sha256(q.encode()).hexdigest(): p for q, p in json.loads(raw).items()}
        if predictions.keys() != truth.keys() or predictions.keys() != records.keys():
            raise ValueError("Different query inventories")
        for key, (n, a, b, first, second) in records.items():
            labels = sorted(truth[key])
            values = predictions[key]
            ranked = sorted(values, key=lambda skill: (values[skill], skill), reverse=True)[:15]
            hits = [(i, labels.index(skill) + 1) for i, skill in enumerate(ranked) if skill in truth[key]]
            column = "".join(str(number) for _, number in hits) or "-"
            mask = sum(1 << i for i, _ in hits)
            if len(labels) != n or (mask, column) != ((a, first), (b, second))[index]:
                raise ValueError("Ranking does not reproduce the recorded labels")


def verify(folder=None):
    scores = json.loads(
        checked(STUDY / "scores.json", "71550a6e298daedbde1132bf692d0ab827e7256fc1aa59dde8d438bc5c1d7f44")
    )
    hits = checked(STUDY / "hits.tsv", scores["hits_sha256"]).decode("ascii")
    labels = checked(HERE / "labels.txt", "4c1855975fee358ba22013d4d71061eed3ba954d10553ee12dc107ebe3c279ed")
    records = {}
    for line, pair in zip(hits.splitlines(), labels.decode("ascii").splitlines(), strict=True):
        key, _, count, a, b = line.split("\t")
        first, second = pair.split()
        records[key] = (int(count), int(a), int(b), first, second)
    if len(records) != scores["summary"]["queries"]:
        raise ValueError("Incomplete test split")
    if folder is not None:
        replay(folder, scores, records)
    return {k: compare(records.values(), k) for k in (5, 10, 15)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="Local directory with predictions and publisher labels")
    args = parser.parse_args()
    print(json.dumps({"predictions_checked": args.replay is not None, "results": verify(args.replay)}, indent=2))
