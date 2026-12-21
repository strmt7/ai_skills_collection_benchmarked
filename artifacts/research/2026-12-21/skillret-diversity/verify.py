"""Reproduce the query overlap experiment on the frozen SkillRet training panel."""

import argparse
import hashlib
import json
import runpy
from itertools import pairwise
from pathlib import Path

BASE = Path("artifacts/research/2026-12-20/retrieval-depth")
ORDERS = "7dc85d6b43e1a1f02d2c74dd0898c03f63f74842177df8522b39c7ad7824628c"
CANDIDATE = "5e073750565a25dc35f7c00935189db8ac208b694d3ee415c3809db21676c57e"


def checked(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Unexpected {path.name}")
    return raw


def diversify(order, scores, matches):
    """Discount the largest query-term Jaccard overlap. Keep baseline ties stable."""
    remaining = order.copy()
    selected = []

    def adjusted(key):
        a = matches[key]
        penalty = 0.0
        for other in selected:
            b = matches[other]
            penalty = max(penalty, (a & b).bit_count() / max(1, (a | b).bit_count()))
        return scores[key] / (1 + penalty)

    while remaining and len(selected) < 9:
        winner = max(remaining, key=adjusted)
        selected.append(winner)
        remaining.remove(winner)
    return selected


def choose(index, words):
    scores = index._full.scores(words, phrases=False)
    for key, score in index._summary.scores(words, phrases=True).items():
        scores[key] += score
    for key, score in index._body.scores(words, index._norms).items():
        scores[key] += score
    order = sorted(scores, key=lambda key: (-scores[key], key))[:50]
    matches = dict.fromkeys(order, 0)
    for i, word in enumerate(dict.fromkeys(words)):
        for key, _ in index._full.postings.get(word, ()):
            if key in matches:
                matches[key] |= 1 << i
    return order[:9], diversify(order, scores, matches)


def replay(study, data, rows):
    source = Path("tools/_package_ranking.py")
    checked(source, study["RANKER"])
    program = runpy.run_path(str(source))
    queries = {k: program["_tokens"](text) for k, text in study["requests"](data).items()}
    terms = set()
    for words in queries.values():
        terms.update(words)
        terms.update(pairwise(words))
    docs = (
        program["Document"](r["id"], r["name"], r["description"], r["skill_md"])
        for r in study["records"](data, "skills")
    )
    index = program["_Ranking"](docs, terms)
    require = study["require"]
    require(len(index._full.lengths) == 10123, "Wrong skill count")
    pairs = {key: choose(index, words) for key, words in queries.items()}
    encoded = json.dumps(pairs, separators=(",", ":")).encode()
    require(hashlib.sha256(encoded).hexdigest() == ORDERS, "Prediction order changed")
    labels = {key: set() for key in pairs}
    for row in study["records"](data, "qrels"):
        key = study["digest"](row["query_id"])
        if key in labels:
            skill = row["skill_id"]
            require(
                row["relevance"] == 1 and skill in index._full.lengths and skill not in labels[key], "Invalid label"
            )
            labels[key].add(skill)
    for key, (base, candidate) in pairs.items():
        truth = labels[key]
        require(base[:1] == candidate[:1], "First result changed")
        masks = ["".join(str(int(skill in truth)) for skill in order) for order in (base, candidate)]
        require(rows[key[:16]] == (len(truth), *masks), "Replay differs")


def metrics(rows, k):
    counts = [(n, a[:k].count("1"), b[:k].count("1")) for n, a, b in rows]

    def outcome(i):
        return dict(
            any=sum(r[i] > 0 for r in counts),
            complete=sum(r[i] == r[0] for r in counts),
            mean_recall=round(sum(r[i] / r[0] for r in counts) / len(counts), 6),
        )

    return dict(
        requests=len(counts),
        baseline=outcome(1),
        candidate=outcome(2),
        gained_complete=sum(a < n == b for n, a, b in counts),
        lost_complete=sum(a == n > b for n, a, b in counts),
    )


def compute(folder, data=None):
    script = BASE / "verify.py"
    checked(script, "7c8371e54eae752cc166fb85bb12418cc0a1a776c548947970e4535267002cbe")
    study = runpy.run_path(str(script))
    hits = checked(BASE / "hits.tsv", "cbe55a0d4c7741d548772449fcb4389db68d2c6435e2d176e826f47c6f1f6d0c")
    prior = study["outcomes"](hits)
    masks = checked(folder / "candidate.txt", CANDIDATE).decode("ascii").splitlines()
    rows = {}
    for (key, (n, _, baseline)), mask in zip(prior.items(), masks, strict=True):
        if len(mask) != len(baseline) or mask[:1] != baseline[:1] or set(mask) - set("01") or mask.count("1") > n:
            raise ValueError("Invalid candidate")
        rows[key] = (n, baseline, mask)
    if data is not None:
        replay(study, data, rows)
    return {
        str(k): {
            str(group or "all"): metrics([r for r in rows.values() if not group or r[0] == group], k)
            for group in (0, 1, 2, 3)
        }
        for k in (1, 3, 6, 9)
    }


def verify(folder, data=None):
    result = compute(folder, data)
    if (json.dumps(result, indent=2) + "\n").encode() != (folder / "scores.json").read_bytes():
        raise ValueError("Results differ")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Replay from the three pinned training files")
    args = parser.parse_args()
    print(json.dumps(verify(Path(__file__).parent, args.data)["3"], indent=2))
