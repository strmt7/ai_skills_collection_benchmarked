"""Verify the frozen window experiment offline or replay with the pinned training files."""

import argparse
import hashlib
import json
import math
import runpy
import statistics
import unicodedata
from collections import defaultdict, deque
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
REFERENCE = "bca65e9e3b5a351aa192440efa4ec8109a94de66b5383de6402c657d2c97b5b1"
RANKER = "0ff80e42104d95a2c5bd7cd2cc0c78c1410fcee950f07b767d333849c8a10ea8"


def require(ok, problem):
    if not ok:
        raise ValueError(problem)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def outcomes(path):
    header, *body = path.read_text("utf-8").splitlines()
    require(header == "query_hash\trelevant\tbaseline\twindow" and len(body) == 4096, "Unexpected roster")
    rows = {}
    for line in body:
        key, n, a, b = line.split("\t")
        require(len(key) == 16 and key not in rows and all(c in "0123456789abcdef" for c in key), "Ambiguous request")
        row = int(n), int(a), int(b)
        require(
            1 <= row[0] <= 3 and all(0 <= m < 1024 and m.bit_count() <= row[0] for m in row[1:]), "Impossible outcome"
        )
        rows[key] = row
    return rows


def metrics(rows, reference):
    result = {}
    for name, sizes in {"all": {1, 2, 3}, "single": {1}, "multiple": {2, 3}, "two": {2}, "three": {3}}.items():
        sample = [r for r in rows.values() if r[0] in sizes]
        result[name] = {"requests": len(sample)}
        for k in (3, 5, 10):
            a, x = reference["metrics"](sample, k, 1)
            b, y = reference["metrics"](sample, k, 2)
            differences = [right - left for left, right in zip(x, y, strict=True)]
            change = statistics.mean(differences)
            margin = 1.96 * statistics.stdev(differences) / math.sqrt(len(sample))
            result[name][str(k)] = dict(
                installed=a,
                proposed=b,
                change=round(change, 8),
                approximate_95=[round(change - margin, 8), round(change + margin, 8)],
                wins=sum(d > 0 for d in differences),
                losses=sum(d < 0 for d in differences),
                ties=differences.count(0),
            )
    return result


def selection(tr, inputs, s):
    representatives = {}
    for row in s["records"](tr, "queries", inputs):
        group = row["original_id"]
        item = s["digest"](row["id"]), row["query"]
        if group not in representatives or item < representatives[group]:
            representatives[group] = item
    used = set()
    selected = {}
    for pos, group in enumerate(sorted(representatives, key=lambda g: s["digest"]("skill-discovery-v1/" + g))):
        key, text = representatives[group]
        normalized = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
        if pos >= 6656 and normalized not in used:
            selected[key] = text
            if len(selected) == 12288:
                break
        used.add(normalized)
    return dict(list(selected.items())[8192:])


def replay(tr, source, s, report, rows):
    require(sha(source) == RANKER, "Use the reviewed body-pair ranking program")
    inputs = report["inputs"]
    queries = selection(tr, inputs, s)
    require([key[:16] for key in queries] == list(rows), "Selected group order differs")
    text = "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in queries.items())
    require(s["digest"](text) == report["ranking"]["inputs"]["text"], "Projected requests changed")
    lib = runpy.run_path(str(source))
    tokens = lib["_tokens"]

    def pairs(text):
        return dict.fromkeys(tuple(sorted((a, b))) for a, b in pairwise(tokens(text)) if a != b)

    requested = {pair for text in queries.values() for pair in pairs(text)}
    partners = defaultdict(set)
    for a, b in requested:
        partners[a].add(b)
        partners[b].add(a)
    matches = defaultdict(list)

    def pool():
        for row in s["records"](tr, "skills", inputs):
            body = row["skill_md"]
            previous = deque(maxlen=4)
            present = set()
            for word in tokens(body):
                if word in partners:
                    for other in partners[word].intersection(previous):
                        present.add(tuple(sorted((other, word))))
                previous.append(word)
            for key in present:
                matches[key].append(row["id"])
            yield lib["Document"](row["id"], row["name"], row["description"], body)

    engine = lib["TaskIndex"](pool())
    index = engine._ranking
    require(len(index._norms) == 10123, "Wrong document count")

    lines = []
    for key, text in queries.items():
        words = tokens(text)
        scores = index._full.scores(words, phrases=False)
        for field in [index._summary.scores(words, phrases=True), index._body.scores(words, index._norms)]:
            for doc, amount in field.items():
                scores[doc] += amount
        base = sorted(scores, key=lambda d: (-scores[d], d))[:10]
        for keypair in pairs(text):
            found = matches.get(keypair, ())
            weight = math.log(10124 / (len(found) + 0.5))
            for doc in found:
                scores[doc] += weight / (1 + index._norms[doc])
        alternative = sorted(scores, key=lambda d: (-scores[d], d))[:10]
        lines.append(json.dumps([key, base, alternative]) + "\n")
    digest = s["digest"]("".join(lines))
    require(digest == report["ranking"]["output_sha256"], "Ordered predictions changed")

    truth = {key: set() for key in queries}
    for row in s["records"](tr, "qrels", inputs):
        key = s["digest"](row["query_id"])
        if key in truth:
            require(row["relevance"] == 1 and row["skill_id"] not in truth[key], "Unexpected judgment")
            truth[key].add(row["skill_id"])
    for line in lines:
        key, *choices = json.loads(line)
        hits = tuple(sum(1 << j for j, doc in enumerate(ids) if doc in truth[key]) for ids in choices)
        require(rows[key[:16]] == (len(truth[key]), *hits), "Judgment mismatch")


def criteria(results):
    """Apply the prior eleven criteria, preserving every failed check."""
    top = results["all"]["3"]
    gates = {
        "minimum_gain": top["change"] >= 0.01,
        "lower_positive": top["approximate_95"][0] > 0,
        "first": top["proposed"]["first"] >= top["installed"]["first"],
    }
    for k in ("3", "5"):
        block = results["all"][k]
        for metric in ("recall", "complete", "misses"):
            old, new = block["installed"][metric], block["proposed"][metric]
            gates[f"{metric}@{k}"] = new <= old if metric == "misses" else new >= old
    for name in ("single", "multiple"):
        block = results[name]["3"]
        gates[f"{name}_complete@3"] = block["proposed"]["complete"] >= block["installed"]["complete"]
    return gates


def verify(folder):
    report = json.loads((folder / "review.json").read_bytes())
    original = folder.parent / "body-pair-ranking" / "verify.py"
    require(sha(original) == REFERENCE, "Unexpected reference implementation")
    reference = runpy.run_path(str(original))
    for name in ("protocol.md", "hits.tsv", "verify.py"):
        require(sha(folder / name) == report["artifacts"][name], "Evidence changed: " + name)
    rows = outcomes(folder / "hits.tsv")
    results = metrics(rows, reference)
    require(results == report["metrics"], "Recorded metrics changed")
    gates = criteria(results)
    require(
        gates == report["criteria"] and all(type(v) is bool for v in report["criteria"].values()), "Criteria changed"
    )
    require(not all(gates.values()) and report["adopted"] is False, "Decision mismatch")
    ranking = report["ranking"]
    require(report["counted_model_attempts"] == 0 and report["split"] == "train", "Study scope changed")
    require(ranking["count"] == len(rows) and ranking["documents"] == 10123, "Roster changed")
    require(
        ranking["inputs"]["method"] == RANKER and ranking["inputs"]["skills"] == report["inputs"]["skills"],
        "Input mismatch",
    )
    require(ranking["scripts"]["protocol.md"] == report["artifacts"]["protocol.md"], "Protocol changed")
    require(
        ranking["output_sha256"] == "bf9fc04df87ef0cfeac7aa87397945033f8f2fb6678a666f9a0976bd009bde10",
        "Prediction identity changed",
    )
    return report, rows, reference


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--data", type=Path, help="SkillRet root with skills, queries and qrels training files")
    parser.add_argument("--ranker", type=Path, default=Path("tools/_package_ranking.py"))
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    report, rows, reference = verify(HERE)
    if args.data:
        replay(args.data, args.ranker, reference, report, rows)
    print(json.dumps(dict(requests=len(rows), replayed=bool(args.data), adopted=report["adopted"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
