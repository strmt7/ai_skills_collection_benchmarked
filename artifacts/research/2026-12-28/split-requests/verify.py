"""Replay a fixed comparison of second choices under simulated availability."""

import argparse
import hashlib
import json
import re
import sys
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
PANEL = 2048
GROUPS = 12
ROSTER = "ffc81a7fb02c1fcc89bf5169ef11e272f65b537b8d02e2a25bb09745e42f91cb"
RANKER = "7d34baefae19c2e4b4822eafed2ee803d586ed3d9cad41a1b019130caff524f7"
INPUTS = {
    "queries": "e1189e402c74d11ba57af3bbc60308cc4a9b51f29f2de265e541d0599067624c",
    "skills": "b4978863f6c36c1d42af4a779f86b8e5809b4709c353aa698ec494e3ed663a2b",
    "qrels": "7480dbf936eeee9905c752a681b029bae8e13f67dcacdf4b716684ca21da83e1",
}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def group(key):
    return int(digest(key), 16) % GROUPS


def selected(roster):
    raw = roster.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ROSTER:
        raise ValueError("Unexpected development roster")
    return sorted(raw.decode("ascii").splitlines(), key=lambda key: digest("clause-review-v1/" + key))[: 2 * PANEL]


def records(data, kind):
    with (data / kind / "train.jsonl").open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != INPUTS[kind]:
            raise ValueError(f"Changed training input for {kind}")
        stream.seek(0)
        for line in stream:
            yield json.loads(line)


def parts(text):
    chunks = [s.strip() for s in re.split(r"[\n\r;]+|(?<=[.!?])\s+", text) if s.strip()]
    return chunks if 2 <= len(chunks) <= 7 else []


def choices(index, requests):
    def ranked(words, limit):
        keys = index.rank(words)[:limit]
        scope = index.explain(words, keys)
        return [(key, bool(scope[key]["scope"])) for key in keys]

    full, *fragments = requests
    top = ranked(full, 2)
    if len(top) != 2:
        raise ValueError("Incomplete full ranking")
    first, second = top
    available = second[1] and group(first[0]) != group(second[0])
    winners = [ranked(words, 1) for words in fragments] if available else []
    corroborated = all([(key, True)] in winners for key, _ in top)
    return first, second, len(fragments), corroborated


def predict(data, roster):
    source = Path("tools/_package_ranking.py").resolve()
    if hashlib.sha256(source.read_bytes()).hexdigest() != RANKER:
        raise ValueError("Ranking input changed")
    sys.path.insert(0, str(source.parent))
    try:
        import _package_ranking as rank
    finally:
        sys.path.pop(0)
    if Path(rank.__file__).resolve() != source:
        raise ValueError("Unexpected ranking implementation")
    keys = selected(roster)
    wanted = set(keys)
    queries = {}
    terms = set()
    for row in records(data, "queries"):
        key = digest(row["id"])
        if key in wanted:
            text = row["query"]
            queries[key] = [rank._tokens(query) for query in (text, *parts(text))]
            for words in queries[key]:
                terms.update(words)
                terms.update(pairwise(words))
    if queries.keys() != wanted or len(queries) != 2 * PANEL:
        raise ValueError("Missing request")
    docs = (rank.Document(r["id"], r["name"], r["description"], r["skill_md"]) for r in records(data, "skills"))
    index = rank._Ranking(docs, terms)
    if len(index._full.lengths) != 10123:
        raise ValueError("Incorrect skill count")
    return {key: choices(index, queries[key]) for key in keys}


def encode(predictions):
    return json.dumps(predictions, separators=(",", ":")).encode()


PREDICTIONS = "709e9aa4e17aeb874de0fec3bd209d0eba85be5c634ab4e47e958795bb9078b6"


def outcome(skill, relevant, available):
    if skill in relevant:
        return "H"
    return "U" if group(skill) in available else "N"


def grade(data, predictions):
    if hashlib.sha256(encode(predictions)).hexdigest() != PREDICTIONS:
        raise ValueError("Prediction drift before scoring")
    labels = {key: set() for key in predictions}
    for row in records(data, "qrels"):
        key = digest(row["query_id"])
        if key in labels:
            skill = row["skill_id"]
            if row["relevance"] != 1 or skill in labels[key]:
                raise ValueError("Unexpected relevance label")
            labels[key].add(skill)
    rows = ["query\tlabels\tavailable\tparts\twinner\tsecond\tsplit"]
    for key, ((first, scope), (second, matched), size, proven) in predictions.items():
        relevant = labels[key]
        available = {group(name) for name in relevant}

        winner = outcome(first, relevant, available) if scope else "."
        extra = outcome(second, relevant, available) if matched and group(first) != group(second) else "."
        split = extra if proven else "."
        rows.append(f"{key[:16]}\t{len(relevant)}\t{len(available)}\t{size}\t{winner}\t{extra}\t{split}")
    return ("\n".join(rows) + "\n").encode()


def interval(hits, n):
    if not n:
        return None
    z = 1.959963984540054
    middle = hits + z**2 / 2
    radius = z * (hits * (1 - hits / n) + z**2 / 4) ** 0.5
    return [round((middle + sign * radius) / (n + z**2), 6) for sign in (-1, 1)]


def totals(rows):
    available = sum(row[1] for row in rows)
    n = len(rows)
    stats = {}
    for index, name in enumerate(("winner", "second", "split"), 3):
        outcomes = [row[index] for row in rows]
        offers = n - outcomes.count(".")
        hits = outcomes.count("H")
        base = stats.get("winner", {})
        stats[name] = {
            "offers": offers,
            "hits": hits,
            "unjudged": offers - hits,
            "no_label_available": outcomes.count("N"),
            "labeled_share": round(hits / offers, 6) if offers else None,
            "interval": interval(hits, offers),
            "total_abstentions": GROUPS * n - offers - base.get("offers", 0),
            "total_missed_available": available - hits - base.get("hits", 0),
        }
    return {"requests": n, "eligible_splits": sum(row[2] > 0 for row in rows), "available": available, **stats}


def summarize(raw):
    header, *lines = raw.decode("ascii").splitlines()
    if header != "query\tlabels\tavailable\tparts\twinner\tsecond\tsplit" or len(lines) != 2 * PANEL:
        raise ValueError("Unexpected row count or header")
    seen = set()
    rows = []
    for line in lines:
        key, count, groups, parts_count, winner, second, split = line.split("\t")
        labels, available, size = int(count), int(groups), int(parts_count)
        if key in seen or not re.fullmatch("[0-9a-f]{16}", key):
            raise ValueError("Invalid request identity")
        seen.add(key)
        if not 1 <= available <= min(labels, GROUPS) or size not in {0, 2, 3, 4, 5, 6, 7}:
            raise ValueError("Invalid request counts")
        if winner not in {".", "H", "U", "N"} or second not in {".", "H", "U", "N"}:
            raise ValueError("Invalid outcome")
        if split not in {".", second} or (split != "." and not size):
            raise ValueError("Invalid split decision")
        if sum(c in "HU" for c in (winner, second)) > available or (winner + second).count("N") > GROUPS - available:
            raise ValueError("Inconsistent availability")
        rows.append((labels, available, size, winner, second, split))
    results = {}
    for name, panel in (("first", rows[:PANEL]), ("second", rows[PANEL:]), ("both", rows)):
        results[name] = {
            "all": totals(panel),
            "single": totals([row for row in panel if row[0] == 1]),
            "multiple": totals([row for row in panel if row[0] > 1]),
        }
    return results


def passes(panel):
    split, second = panel["split"], panel["second"]
    return (
        split["offers"] >= 50
        and split["hits"] > split["unjudged"]
        and split["hits"] * second["offers"] > second["hits"] * split["offers"]
    )


PLAN = "0be566295b9c367c2ae4e8c59b8ea15ecad60b48ea9dbf8fbc381fb34da87183"

TABLE = "6970c563bf8d47bc99a21d2ca7d7f152aa7362efdfe8dbfac2562c1146e42b76"

NEXT = "8851c8169f5222baa93f15ae5cd8da1915ae2dcbeea61250c1a0e012ce4d0a2c"


def remaining(roster, raw):
    chosen = selected(roster)
    if [line.split("\t")[0] for line in raw.decode("ascii").splitlines()[1:]] != [key[:16] for key in chosen]:
        raise ValueError("Unexpected assignment order")
    retired = set(chosen)
    keys = [key for key in roster.read_text("ascii").splitlines() if key not in retired]
    result = "".join(key + "\n" for key in keys).encode()
    if hashlib.sha256(result).hexdigest() != NEXT:
        raise ValueError("Unexpected remaining roster")
    return result


def verify(roster=None, data=None):
    raw = (HERE / "hits.tsv").read_bytes()
    if hashlib.sha256(raw).hexdigest() != TABLE or hashlib.sha256((HERE / "study.md").read_bytes()).hexdigest() != PLAN:
        raise ValueError("Study or outcome drift")
    result = summarize(raw)
    if result != json.loads((HERE / "results.json").read_bytes()):
        raise ValueError("Score drift")
    ids = remaining(roster, raw) if roster is not None else None
    if data is not None:
        if roster is None:
            raise ValueError("Full replay requires the original roster")
        if grade(data, predict(data, roster)) != raw:
            raise ValueError("Outcome drift")
    return result, ids


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, help="Local 20,050-ID roster from retrieval-cohorts")
    parser.add_argument("--data", type=Path, help="Pinned training root for full replay")
    parser.add_argument("--export-remaining", type=Path, help="New local file for the unused IDs")
    args = parser.parse_args()
    if (args.data or args.export_remaining) and not args.roster:
        parser.error("--data and --export-remaining require --roster")
    results, ids = verify(args.roster, args.data)
    if args.export_remaining:
        with args.export_remaining.open("xb") as stream:
            stream.write(ids)
    print(json.dumps(results, indent=2))
    print("Manual review screen:", all(passes(results[name]["all"]) for name in ("first", "second")))


if __name__ == "__main__":
    main()
