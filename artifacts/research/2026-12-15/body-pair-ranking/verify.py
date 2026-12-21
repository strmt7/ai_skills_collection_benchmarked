"""Recompute paired SkillRet training metrics or replay the two pinned search programs."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import runpy
import statistics
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZE = 4096
ROUNDS = ("development", "replication")
METHODS = {
    "previous": "599601e1f3ec30ef0cf9ea3518abd0dbeda3dc80d3db551a8bc86e4bc0db79bb",
    "current": "0ff80e42104d95a2c5bd7cd2cc0c78c1410fcee950f07b767d333849c8a10ea8",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def outcomes(path):
    lines = path.read_text("utf-8").splitlines()
    require(len(lines) == 1 + 2 * SIZE and lines[0] == "query_hash\trelevant\tprevious\tcurrent", "Unexpected roster")
    rows = {}
    for line in lines[1:]:
        key, count, previous, current = line.split("\t")
        require(len(key) == 16 and key not in rows and all(c in "0123456789abcdef" for c in key), "Invalid query")
        n, a, b = int(count), int(previous), int(current)
        require(1 <= n <= 3 and all(0 <= mask < 1024 and mask.bit_count() <= n for mask in (a, b)), "Invalid hits")
        rows[key] = (n, a, b)
    return rows


def metrics(rows, cutoff, slot):
    discount = [1 / math.log2(rank + 2) for rank in range(cutoff)]
    ndcg = []
    recalls = []
    first = 0
    for row in rows:
        mask = row[slot]
        first += mask & 1
        found = [weight for i, weight in enumerate(discount) if mask & (1 << i)]
        ndcg.append(sum(found) / sum(discount[: row[0]]))
        recalls.append(len(found) / row[0])
    return dict(
        ndcg=round(statistics.mean(ndcg), 8),
        recall=round(statistics.mean(recalls), 8),
        complete=recalls.count(1),
        misses=recalls.count(0),
        first=first,
    ), ndcg


def summarize(rows):
    results = {}
    for i, name in enumerate(ROUNDS):
        sample = list(rows.values())[i * SIZE : (i + 1) * SIZE]
        results[name] = {}
        for group, sizes in (
            ("all", (1, 2, 3)),
            ("single", (1,)),
            ("two", (2,)),
            ("three", (3,)),
            ("multiple", (2, 3)),
        ):
            selected = [r for r in sample if r[0] in sizes]
            block = results[name][group] = {"count": len(selected)}
            for cutoff in (3, 5, 10):
                previous, left = metrics(selected, cutoff, 1)
                current, right = metrics(selected, cutoff, 2)
                changes = [b - a for a, b in zip(left, right, strict=True)]
                delta = statistics.mean(changes)
                margin = 1.96 * statistics.stdev(changes) / math.sqrt(len(changes))
                block[str(cutoff)] = dict(
                    previous=previous,
                    current=current,
                    change=round(delta, 8),
                    approximate_95=[round(delta - margin, 8), round(delta + margin, 8)],
                    wins=sum(d > 0 for d in changes),
                    losses=sum(d < 0 for d in changes),
                    ties=changes.count(0),
                )
    return results


def records(data, kind, expected):
    with (data / kind / "train.jsonl").open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == expected[kind], "Training input changed")
        stream.seek(0)
        for line in stream:
            yield json.loads(line)


def project(data, inputs):
    groups = {}
    for row in records(data, "queries", inputs):
        key = row["original_id"]
        identity = digest(row["id"])
        if key not in groups or identity < groups[key][0]:
            groups[key] = identity, row["query"]
    seen = set()
    selected = {}
    for index, key in enumerate(sorted(groups, key=lambda g: digest("skill-discovery-v1/" + g))):
        identity, text = groups[key]
        normalized = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
        if index >= 6656 and normalized not in seen:
            selected[identity] = text
            if len(selected) == 2 * SIZE:
                break
        seen.add(normalized)
    return selected


def rankings(data, inputs, source, requests):
    require(file_digest(source) in METHODS.values(), "Expected an exact reviewed ranking program")
    program = runpy.run_path(str(source))
    documents = (
        program["Document"](r["id"], r["name"], r["description"], r["skill_md"])
        for r in records(data, "skills", inputs)
    )
    index = program["TaskIndex"](documents)
    return [index.rank(text)[:10] for text in requests.values()]


def replay(data, source, report, rows):
    inputs = report["inputs"]
    queries = project(data, inputs)
    require([q[:16] for q in queries] == list(rows), "Selected request order differs")
    for i, name in enumerate(ROUNDS):
        batch = list(queries.items())[i * SIZE : (i + 1) * SIZE]
        text = "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in batch)
        require(digest(text) == report["rankings"][name]["requests"], "Request projection differs")
    fingerprint = file_digest(source)
    require(fingerprint in METHODS.values(), "Unrecognized ranker revision")
    role = next(name for name, value in METHODS.items() if value == fingerprint)
    slot = 1 if role == "previous" else 2
    lists = rankings(data, inputs, source, queries)
    for i, name in enumerate(ROUNDS):
        block = list(zip(queries, lists, strict=True))[i * SIZE : (i + 1) * SIZE]
        actual = digest("".join(json.dumps([q, order]) + "\n" for q, order in block))
        require(actual == report["rankings"][name][role], "Ordered top ten changed")
    truth = {key: set() for key in queries}
    for item in records(data, "qrels", inputs):
        key = digest(item["query_id"])
        if key in truth:
            require(item["relevance"] == 1 and item["skill_id"] not in truth[key], "Invalid relevance entry")
            truth[key].add(item["skill_id"])
    for key, order in zip(queries, lists, strict=True):
        expected = rows[key[:16]]
        hits = sum(1 << j for j, skill in enumerate(order) if skill in truth[key])
        require(len(truth[key]) == expected[0] and hits == expected[slot], "Relevance outcome changed")
    return role


def passes_protocol(groups):
    top = groups["all"]["3"]
    if top["change"] < 0.01 or top["approximate_95"][0] <= 0 or top["current"]["first"] < top["previous"]["first"]:
        return False
    for cutoff in ("3", "5"):
        block = groups["all"][cutoff]
        left, right = block["previous"], block["current"]
        if right["misses"] > left["misses"] or any(right[k] < left[k] for k in ("recall", "complete")):
            return False
    for group in ("single", "multiple"):
        block = groups[group]["3"]
        if block["current"]["complete"] < block["previous"]["complete"]:
            return False
    return True


def verify(folder):
    report = json.loads((folder / "results.json").read_bytes())
    rows = outcomes(folder / "hits.tsv")
    require(file_digest(folder / "hits.tsv") == report["hits_sha256"], "Hit records differ")
    require(file_digest(folder / "protocol.md") == report["protocol_sha256"], "Protocol changed")
    require(report["results"] == summarize(rows), "Metrics differ from observed hits")
    require(report["methods"] == METHODS, "Ranking program hashes differ")
    for name in ROUNDS:
        require(passes_protocol(report["results"][name]), "Protocol criteria failed")
    return report, rows


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Directory containing the three original training files")
    parser.add_argument(
        "--ranker", type=Path, default=Path("tools/_package_ranking.py"), help="Reviewed current or previous ranker"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report, rows = verify(HERE)
    role = replay(args.data, args.ranker, report, rows) if args.data else None
    print(json.dumps({"requests": len(rows), "implementation_replayed": role}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
