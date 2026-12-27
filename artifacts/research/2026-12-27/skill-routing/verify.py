"""Verify the SkillRet eligibility study. Supply --data for a complete offline replay."""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
import sys
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[3] / "tools"
BASE = HERE.parents[1] / "2026-12-15/body-pair-ranking"
SIZE = 4096
PINNED = {
    BASE / "verify.py": "bca65e9e3b5a351aa192440efa4ec8109a94de66b5383de6402c657d2c97b5b1",
    BASE / "results.json": "c88eff31cd26e0964fec4bbabc90b659f6a3f9be0edde1d89722693aa5a71296",
    BASE / "hits.tsv": "23885e55fd1891cfa79d77ebb1951e09a4b3d75c050cbf2eb522bcf289f7a2e8",
    HERE / "study.md": "5acf4481cd46532fd234e0da649be03c58a4d389bd8ccef2fd44b8d841a47c05",
    HERE / "pairs.txt": "85b0f5fe4b90d572cd4c96f4455efedf0e49d16e07350448ef6c8a6284a60c6c",
}
PROGRAM = {
    TOOLS / "_installed_search.py": "dfc8d8ba003e1921bc501c03e1b2809a3e52251e47f0c3c69f06f0d2901ad50c",
    TOOLS / "_package_ranking.py": "7d34baefae19c2e4b4822eafed2ee803d586ed3d9cad41a1b019130caff524f7",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify_inputs(files):
    for path, digest in files.items():
        check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"Changed input {path.name}")


def validate(pair, original):
    """Both availability conditions must describe the same full-library winner."""
    count, _, hits = original
    check(len(pair) == 6, "Expected two observations")
    left, right = pair[:3], pair[3:]
    for possible, before, after in (left, right):
        check(possible in "+-" and before in "HU." and after in "HUXB.", "Invalid observation")
        check(possible == "+" or "H" not in (before, after), "Hit without an available label")
    check(1 <= pair.count("+") <= count, "Inconsistent eligibility")
    results = left[2] + right[2]
    check(results == ".." or results.count("X") == 1 and "." not in results, "Inconsistent winner")
    if hits & 1:
        check(any(item[0] == "+" and item[2] in "HB" for item in (left, right)), "Lost full-library winner")
    else:
        check("H" not in results, "Unexpected full-library hit")


def counts(items):
    def tally(column):
        values = [item[column] for item in items]
        hits, unknown = values.count("H"), values.count("U")
        return {"hits": hits, "unjudged": unknown, "abstained": len(items) - hits - unknown}

    return {
        "conditions": len(items),
        "filtered": tally(1),
        "recommend": tally(2),
        "gains": sum(before != "H" and after == "H" for _, before, after in items),
        "losses": sum(before == "H" and after != "H" for _, before, after in items),
    }


def summarize(pairs):
    results = {}
    for panel, rows in (("first", pairs[:SIZE]), ("second", pairs[SIZE:]), ("both", pairs)):
        items = [item for pair in rows for item in (pair[:3], pair[3:])]
        total = counts(items)
        saved = total["filtered"]["unjudged"] - total["recommend"]["unjudged"]
        results[panel] = {
            "all": total,
            "available": counts([item for item in items if item[0] == "+"]),
            "unavailable": counts([item for item in items if item[0] == "-"]),
            "break_even": round((total["losses"] - total["gains"]) / saved, 6) if saved > 0 else None,
        }
    return results


def side(key):
    return hashlib.sha256(key.encode()).digest()[-1] & 1


def replay(data, study, roster):
    """Rank without access to labels, then compare every row in the original order."""
    verify_inputs(PROGRAM)
    sys.path.insert(0, str(TOOLS))
    import _installed_search as search
    import _package_ranking as rank

    inputs = json.loads((BASE / "results.json").read_bytes())["inputs"]
    queries = study["project"](data, inputs)
    check([key[:16] for key in queries] == list(roster), "Request order changed")
    terms: set[str | tuple[str, str]] = set()
    for text in queries.values():
        words = rank._tokens(text)
        terms.update(words)
        terms.update(pairwise(words))

    def winners(fold):
        records = study["records"](data, "skills", inputs)
        documents = (
            rank.Document(row["id"], row["name"], row["description"], row["skill_md"])
            for row in records
            if fold is None or side(row["id"]) == fold
        )
        index = rank._Ranking(documents, terms)
        allowed = set(index._full.lengths)
        results = []
        for text in queries.values():
            words = rank._tokens(text)
            top = index.rank(words)[:1]
            scope = index.explain(words, top)[top[0]]["scope"] if top and fold is None else 0
            results.append((top[0] if top else None, scope))
        return allowed, results

    full, best = winners(None)
    halves = [winners(fold) for fold in (0, 1)]
    left, right = (allowed for allowed, _ in halves)
    check(len(full) == 10123 and left.isdisjoint(right) and left | right == full, "Invalid partition")
    labels: dict[str, set[str]] = {key: set() for key in queries}
    for row in study["records"](data, "qrels", inputs):
        key = study["digest"](row["query_id"])
        if key in labels:
            skill = row["skill_id"]
            check(row["relevance"] == 1 and skill in full and skill not in labels[key], "Invalid label")
            labels[key].add(skill)

    def outcome(key, truth):
        return "." if key is None else "H" if key in truth else "U"

    rows = []
    for i, key in enumerate(queries):
        truth = labels[key]
        winner, scope = best[i]
        count, _, mask = roster[key[:16]]
        check(len(truth) == count and (winner in truth) == bool(mask & 1), "Original hit changed")
        pair = ""
        for allowed, filtered in halves:
            decision = search.recommendation(winner, allowed, scope)
            pair += "-" if allowed.isdisjoint(truth) else "+"
            pair += outcome(filtered[i][0], truth)
            pair += {"unavailable": "X", "no_scope": "B", "no_match": ".", "candidate": outcome(winner, truth)}[
                decision
            ]
        rows.append(pair)
    return rows


def verify(data=None):
    verify_inputs(PINNED)
    study = runpy.run_path(str(BASE / "verify.py"))
    roster = study["outcomes"](BASE / "hits.tsv")
    pairs = (HERE / "pairs.txt").read_text("ascii").splitlines()
    for pair, row in zip(pairs, roster.values(), strict=True):
        validate(pair, row)
    scores = summarize(pairs)
    check(scores == json.loads((HERE / "scores.json").read_bytes()), "Study totals changed")
    if data is not None:
        check(replay(data, study, roster) == pairs, "Replay differs from stored pairs")
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Local SkillRet training root with skills, queries and qrels")
    args = parser.parse_args()
    print(json.dumps({"scores": verify(args.data), "replayed": args.data is not None}, indent=2))


if __name__ == "__main__":
    main()
