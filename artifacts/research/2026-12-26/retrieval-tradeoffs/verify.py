"""Replay checkout search on two disjoint SkillRet training panels."""

import argparse
import hashlib
import json
import runpy
import sys
import unicodedata
from itertools import pairwise
from pathlib import Path

BASE = Path("artifacts/research")
ORIGINAL = BASE / "2026-12-20/retrieval-depth/verify.py"
PREDICTIONS = (
    "a2458d84fb48dc0bfdb520cec28cbf0e1ba85db963761249efda04aba58ab641",
    "778092e070fe490b594eea83c847f59be6bac890c3a0a48972410528562d9cb6",
)
HITS = (
    "219b6f407824b089f54533919b2e291d44503698ae051c976fe48184d8cc8e4c",
    "9d46d84098103a26935f34cc520aecff08d6df001a480e5084ebe311a341721d",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prior_ids():
    old = BASE / "2026-12-14/skillret-discovery"
    paths = [old / "pilot.tsv", old / "transfer.tsv", ORIGINAL.with_name("hits.tsv")]
    for name in ("installed-skill-search", "body-pair-ranking", "window-retrieval"):
        paths.append(BASE / "2026-12-15" / name / "hits.tsv")
    prior = {line.split("\t")[0] for path in paths for line in path.read_text("ascii").splitlines()[1:]}
    require(len(prior) == 23040, "Earlier panel membership changed")
    return prior


def select(study, data, prior, panel):
    """Exclude earlier request groups and exact normalized request text before sampling."""
    digest = study["digest"]

    def requests():
        for row in study["records"](data, "queries"):
            text = row["query"]
            normalized = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
            yield digest(row["id"]), row["original_id"], normalized, text

    excluded = set()
    seen = set()
    for key, group, normalized, _ in requests():
        if key[:16] in prior:
            excluded.add(group)
            seen.add(normalized)
    require(len(excluded) == len(seen) == len(prior), "Earlier groups did not resolve uniquely")
    representatives = {}
    for key, group, normalized, text in requests():
        if group in excluded or not normalized or normalized in seen or len(text) > 4096:
            continue
        if group not in representatives or key < representatives[group][0]:
            representatives[group] = key, normalized, text
    chosen = {}
    seed = ("separate-field-v1/", "heading-confirmation-v1/")[panel]
    for group in sorted(representatives, key=lambda g: digest(seed + g)):
        key, normalized, text = representatives[group]
        if normalized not in seen:
            chosen[key] = text
            seen.add(normalized)
        if len(chosen) == 4096:
            break
    require(len(chosen) == 4096, "Incomplete panel")
    return chosen


def replay(study, data, prior, panel):
    source = Path("tools/_package_ranking.py")
    require(hashlib.sha256(source.read_bytes()).hexdigest() == study["RANKER"], "Unexpected ranking code")
    sys.path.insert(0, str(source.parent.resolve()))
    try:
        import _package_ranking as program
        from _package_search import varied_order
    finally:
        sys.path.pop(0)
    queries = {k: program._tokens(text) for k, text in select(study, data, prior, panel).items()}
    terms = set()
    for words in queries.values():
        terms.update(words)
        terms.update(pairwise(words))
    docs = (
        program.Document(r["id"], r["name"], r["description"], r["skill_md"]) for r in study["records"](data, "skills")
    )
    index = program._Ranking(docs, terms)
    require(len(index._full.lengths) == 10123, "Wrong skill count")
    orders = {key: (index.rank(words)[:9], varied_order(index, words)[:9]) for key, words in queries.items()}
    return grade(study, data, orders, panel)


def grade(study, data, orders, panel):
    raw = json.dumps(orders, separators=(",", ":")).encode()
    require(hashlib.sha256(raw).hexdigest() == PREDICTIONS[panel], "Prediction drift before scoring")
    truth = {key: set() for key in orders}
    for row in study["records"](data, "qrels"):
        key = study["digest"](row["query_id"])
        if key in truth:
            skill = row["skill_id"]
            require(row["relevance"] == 1 and skill not in truth[key], "Invalid relevance label")
            truth[key].add(skill)
    rows = ["query\trelevant\tcontrol\tvaried"]
    for key, pair in orders.items():
        labels = truth[key]
        fields = [key[:16], str(len(labels))]
        for order in pair:
            require(len(order) == len(set(order)), "Duplicate prediction")
            fields.append("".join("1" if skill in labels else "0" for skill in order) or "-")
        rows.append("\t".join(fields))
    return ("\n".join(rows) + "\n").encode()


def compare(rows, k):
    counts = [(n, a[:k].count("1"), b[:k].count("1")) for n, a, b in rows.values()]

    def metrics(i):
        return {
            "any": sum(r[i] > 0 for r in counts),
            "complete": sum(r[i] == r[0] for r in counts),
            "mean_recall": round(sum(r[i] / r[0] for r in counts) / len(counts), 6),
        }

    return {
        "control": metrics(1),
        "varied": metrics(2),
        "gained": sum(a < b for _, a, b in counts),
        "lost": sum(a > b for _, a, b in counts),
        "gained_complete": sum(a < n == b for n, a, b in counts),
        "lost_complete": sum(a == n > b for n, a, b in counts),
        "lost_only_hit": sum(a > 0 == b for _, a, b in counts),
        "first_hit": sum(a == 0 < b for _, a, b in counts),
    }


def load_study():
    expected = "7c8371e54eae752cc166fb85bb12418cc0a1a776c548947970e4535267002cbe"
    require(hashlib.sha256(ORIGINAL.read_bytes()).hexdigest() == expected, "Changed training reader")
    return runpy.run_path(str(ORIGINAL))


def verify(folder, data=None):
    study = load_study()
    prior = prior_ids()
    result = {}
    for panel, name in enumerate(("exploration", "confirmation")):
        raw = (folder / f"{name}.tsv").read_bytes()
        require(hashlib.sha256(raw).hexdigest() == HITS[panel], "Changed hit masks")
        # Use the earlier two-ranking parser with its original column names.
        header, body = raw.split(b"\n", 1)
        require(header == b"query\trelevant\tcontrol\tvaried", "Unexpected columns")
        rows = study["outcomes"](b"query\trelevant\tsummary\tfull\n" + body)
        require(prior.isdisjoint(rows), "Reused query")
        if data is not None:
            require(replay(study, data, prior, panel) == raw, "Training replay differs")
        result[name] = {str(k): compare(rows, k) for k in (1, 3, 6, 9)}
        prior.update(rows)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Local SkillRet training directory for full replay")
    args = parser.parse_args()
    print(json.dumps(verify(Path(__file__).parent, args.data), indent=2))
