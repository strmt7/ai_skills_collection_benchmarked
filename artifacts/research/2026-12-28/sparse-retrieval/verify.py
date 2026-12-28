"""Replay a limited-availability study with local SkillRet training files."""

import argparse
import hashlib
import json
import runpy
import sys
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREVIOUS = Path("artifacts/research/2026-12-26/retrieval-tradeoffs")
BUCKETS = 12
PANEL = 2048
PREDICTIONS = "00acf77f9701cc52f70f9e7fd0a490daa0ec017e090311db0aef21cf517278b3"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify_file(path, digest):
    check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"Changed input {path.name}")


def previous():
    script = PREVIOUS / "verify.py"
    verify_file(script, "c4c61c2f7d061cadc056a7a80136ed42b247d661aff65f54a9c929bfe8485221")
    namespace = runpy.run_path(str(script))
    prior = namespace["prior_ids"]()
    for name, digest in zip(("exploration", "confirmation"), namespace["HITS"], strict=True):
        table = PREVIOUS / f"{name}.tsv"
        verify_file(table, digest)
        prior.update(line.split("\t")[0] for line in table.read_text("ascii").splitlines()[1:])
    check(len(prior) == 31232, "Unexpected prior membership")
    return namespace, prior


def bucket(key):
    return int(hashlib.sha256(key.encode()).hexdigest(), 16) % BUCKETS


def predict(study, data, requests):
    """Use only the training queries and documents. Keep two results per request."""
    verify_file(Path("tools/_package_ranking.py"), study["RANKER"])
    sys.path.insert(0, str(Path("tools").resolve()))
    try:
        import _package_ranking as rank
    finally:
        sys.path.pop(0)
    queries = {k: rank._tokens(text) for k, text in requests.items()}
    terms = set()
    for words in queries.values():
        terms.update(words)
        terms.update(pairwise(words))
    headings = {}

    def documents():
        for row in study["records"](data, "skills"):
            key = row["id"]
            headings[key] = rank._tokens(row["name"]), rank._tokens(row["description"])
            yield rank.Document(key, row["name"], row["description"], row["skill_md"])

    index = rank._Ranking(documents(), terms)
    check(len(headings) == 10123, "Wrong skill count")
    predictions = {}
    for key, words in queries.items():
        top = index.rank(words)[:2]
        scope = index.explain(words, top)
        remaining = set(pairwise(words))
        choices = []
        for skill in top:
            name, description = headings[skill]
            pairs = set(pairwise(name)) | set(pairwise(description))
            choices.append((skill, bool(scope[skill]["scope"]), bool(remaining & pairs)))
            remaining.difference_update(pairs)
        predictions[key] = choices
    return predictions, set(headings)


def grade(study, data, predictions, library):
    """Join both panels only after checking their complete ranking and feature digest."""
    encoded = json.dumps(predictions, separators=(",", ":")).encode()
    check(hashlib.sha256(encoded).hexdigest() == PREDICTIONS, "Prediction drift")
    labels = {key: set() for key in predictions}
    for row in study["records"](data, "qrels"):
        key = study["digest"](row["query_id"])
        if key in labels:
            skill = row["skill_id"]
            check(row["relevance"] == 1 and skill in library and skill not in labels[key], "Invalid label")
            labels[key].add(skill)
    rows = ["query\tavailable\twinner\tsecond\tpair"]
    for key, choices in predictions.items():
        truth = labels[key]
        available = {bucket(skill) for skill in truth}
        check(available, "Missing labels")
        results = [".", ".", "."]
        for position, (skill, scope, novel) in enumerate(choices):
            if not scope or (position and bucket(skill) == bucket(choices[0][0])):
                continue
            outcome = "H" if skill in truth else "U" if bucket(skill) in available else "N"
            results[position] = outcome
            if position and novel:
                results[2] = outcome
        rows.append("\t".join([key[:16], str(len(available)), *results]))
    return ("\n".join(rows) + "\n").encode()


def summarize(raw, prior):
    header, *rows = raw.decode("ascii").splitlines()
    check(header == "query\tavailable\twinner\tsecond\tpair" and len(rows) == 2 * PANEL, "Wrong table shape")
    seen = set(prior)
    samples = []
    for line in rows:
        key, count, winner, second, pair = line.split("\t")
        check(key not in seen and len(key) == 16 and all(c in "0123456789abcdef" for c in key), "Invalid query")
        seen.add(key)
        check(winner in {".", "H", "U", "N"} and second in {".", "H", "U", "N"}, "Invalid offer")
        check(pair in {".", second}, "Pair filter changed the offer")
        size = int(count)
        check(1 <= size <= BUCKETS, "Invalid availability")
        check(sum(c in "HU" for c in (winner, second)) <= size, "Too many available offers")
        check((winner + second).count("N") <= BUCKETS - size, "Too many unavailable offers")
        samples.append((size, winner, second, pair))

    def totals(group):
        def offers(column):
            outcomes = [sample[column] for sample in group]
            empty = outcomes.count("N")
            return {"hits": outcomes.count("H"), "unjudged": outcomes.count("U") + empty, "without_label": empty}

        return {
            "requests": len(group),
            "available": sum(sample[0] for sample in group),
            "winner": offers(1),
            "second": offers(2),
            "pair": offers(3),
        }

    return {"first": totals(samples[:PANEL]), "second": totals(samples[PANEL:]), "both": totals(samples)}


def verify(data=None):
    verify_file(HERE / "study.md", "ddf158e8d851a9847cb7ee1fc8cc8136c5c0aab8a33ce2cbdeeda0e7d663fbd9")
    verify_file(HERE / "hits.tsv", "7146534c47de77122a556646d5597e9d0243647a384559a6cb83eea0a8da87cc")
    namespace, prior = previous()
    raw = (HERE / "hits.tsv").read_bytes()
    scores = summarize(raw, prior)
    if data is not None:
        study = namespace["load_study"]()
        requests = namespace["select"](study, data, prior, 0)
        predictions, library = predict(study, data, requests)
        check(grade(study, data, predictions, library) == raw, "Outcome drift")
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Local SkillRet training root for full replay")
    args = parser.parse_args()
    print(json.dumps(verify(args.data), indent=2))
