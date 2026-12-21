"""Recompute the SKILLRET comparison without installing the benchmark stack."""

import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path


def metrics(mask, n, k):
    hits = [i for i in range(k) if mask & (1 << i)]
    dcg = sum(1 / math.log2(i + 2) for i in hits)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(n, k)))
    return {
        f"NDCG@{k}": dcg / ideal,
        f"MAP@{k}": sum(j / (i + 1) for j, i in enumerate(hits, 1)) / n,
        f"Recall@{k}": len(hits) / n,
        f"Precision@{k}": len(hits) / k,
        f"Completeness@{k}": int(len(hits) == n),
    }


def summarize(raw):
    seen = set()
    totals = {method: defaultdict(float) for method in ("bm25", "collection")}
    groups = defaultdict(list)
    positives = 0
    for line in raw.decode("ascii").splitlines():
        query, group, count, a, b = line.split("\t")
        n = int(count)
        if query in seen or not all(re.fullmatch("[0-9a-f]{64}", key) for key in (query, group)) or n < 1:
            raise ValueError("invalid query")
        seen.add(query)
        positives += n
        pair = []
        for method, mask in zip(totals, (int(a), int(b)), strict=True):
            if not 0 <= mask < 1 << 15 or mask.bit_count() > n:
                raise ValueError("invalid hit mask")
            scores = {key: v for k in (5, 10, 15) for key, v in metrics(mask, n, k).items()}
            pair.append(scores["NDCG@5"])
            for key, v in scores.items():
                totals[method][key] += v
        groups[group].append(pair[1] - pair[0])
    size = len(seen)
    g = len(groups)
    if (size, positives) != (4392, 7187) or g < 2:
        raise ValueError("incomplete test split")
    deltas = [v for vs in groups.values() for v in vs]
    mean = math.fsum(deltas) / size
    se = math.sqrt(g / (g - 1) * sum((math.fsum(vs) - len(vs) * mean) ** 2 for vs in groups.values())) / size
    return {
        **{method: {key: round(v / size, 5) for key, v in scores.items()} for method, scores in totals.items()},
        "groups": g,
        "queries": size,
        "positives": positives,
        "delta_ndcg5": round(mean, 6),
        "cluster_interval": [round(mean + i * 1.96 * se, 6) for i in (-1, 1)],
        "wins": sum(v > 0 for v in deltas),
        "ties": deltas.count(0),
        "losses": sum(v < 0 for v in deltas),
    }


def verify(folder):
    record = json.loads((folder / "scores.json").read_bytes())
    raw = (folder / "hits.tsv").read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["hits_sha256"]:
        raise ValueError("hit digest mismatch")
    summary = summarize(raw)
    if record["summary"] != summary or any(
        record["methods"][m]["scores"] != summary[m] for m in ("bm25", "collection")
    ):
        raise ValueError("score mismatch")
    return summary


if __name__ == "__main__":
    print(json.dumps(verify(Path(__file__).parent), indent=2))
