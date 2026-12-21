"""Replay a fixed-depth SkillRet training comparison on local training files."""

import argparse
import hashlib
import json
import runpy
import unicodedata
from itertools import pairwise
from pathlib import Path

INPUTS = {
    "queries": "e1189e402c74d11ba57af3bbc60308cc4a9b51f29f2de265e541d0599067624c",
    "skills": "b4978863f6c36c1d42af4a779f86b8e5809b4709c353aa698ec494e3ed663a2b",
    "qrels": "7480dbf936eeee9905c752a681b029bae8e13f67dcacdf4b716684ca21da83e1",
}
RANKER = "7d34baefae19c2e4b4822eafed2ee803d586ed3d9cad41a1b019130caff524f7"
DEPTH = 9
SIZE = 4096


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def records(data, kind):
    with (data / kind / "train.jsonl").open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == INPUTS[kind], "Unexpected " + kind)
        stream.seek(0)
        for line in stream:
            yield json.loads(line)


def requests(data):
    groups: dict[str, tuple[str, str]] = {}
    for row in records(data, "queries"):
        group = row["original_id"]
        key = digest(row["id"])
        if group not in groups or key < groups[group][0]:
            groups[group] = key, row["query"]
    require(len(groups) == 55402, "Group count changed")
    seen = set()
    eligible = []
    for group in sorted(groups, key=lambda g: digest("skill-discovery-v1/" + g)):
        key, text = groups[group]
        norm = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
        if norm and norm not in seen and len(text) <= 4096:
            eligible.append((key, text))
        seen.add(norm)
    chosen = dict(eligible[-SIZE:])
    require(len(chosen) == SIZE, "Incomplete query inventory")
    return chosen


def rank(program, data, queries, full):
    terms = set()
    for words in queries.values():
        terms.update(words)
        terms.update(pairwise(words))
    docs = (
        program["Document"](r["id"], r["name"], r["description"], r["skill_md"] if full else "")
        for r in records(data, "skills")
    )
    index = program["_Ranking"](docs, terms)
    ids = set(index._full.lengths)
    require(len(ids) == 10123, "Wrong skill count")
    ranked = {}
    for key, words in queries.items():
        ranked[key] = index.rank(words)[:DEPTH]
        if len(ranked) % 1024 == 0:
            print("full" if full else "summary", len(ranked), flush=True)
    return ranked, ids


def replay(data):
    source = Path("tools/_package_ranking.py")
    require(hashlib.sha256(source.read_bytes()).hexdigest() == RANKER, "Unexpected ranking code")
    program = runpy.run_path(str(source))
    queries = {key: program["_tokens"](text) for key, text in requests(data).items()}
    short, ids = rank(program, data, queries, False)
    full, all_ids = rank(program, data, queries, True)
    require(ids == all_ids, "Different skill inventories")
    labels: dict[str, set[str]] = {key: set() for key in queries}
    for row in records(data, "qrels"):
        key = digest(row["query_id"])
        if key in labels:
            skill = row["skill_id"]
            require(row["relevance"] == 1 and skill in ids and skill not in labels[key], "Invalid relevance label")
            labels[key].add(skill)
    rows = []
    for key, truth in labels.items():
        require(truth, "No labels")
        fields = [key[:16], str(len(truth))]
        for order in (short[key], full[key]):
            require(len(order) == len(set(order)), "Duplicate prediction")
            fields.append("".join("1" if skill in truth else "0" for skill in order) or "-")
        rows.append("\t".join(fields))
    return ("query\trelevant\tsummary\tfull\n" + "\n".join(rows) + "\n").encode()


def outcomes(raw):
    lines = raw.decode("ascii").splitlines()
    require(lines and lines[0] == "query\trelevant\tsummary\tfull", "Unexpected columns")
    results = {}
    for line in lines[1:]:
        key, count, *masks = line.split("\t")
        require(
            len(key) == 16 and set(key) <= set("0123456789abcdef") and key not in results, "Invalid or duplicate query"
        )
        n = int(count)
        require(1 <= n <= 10123 and len(masks) == 2, "Invalid label count or condition")
        for mask in masks:
            require(
                mask == "-" or (0 < len(mask) <= DEPTH and set(mask) <= {"0", "1"} and mask.count("1") <= n),
                "Invalid hits",
            )
        results[key] = (n, *[m.removeprefix("-") for m in masks])
    require(len(results) == SIZE, "Incomplete request set")
    return results


def scores(rows):
    result = {}
    for k in (1, 3, 5, 6, 9):
        counts = [(n, left[:k].count("1"), right[:k].count("1")) for n, left, right in rows.values()]
        block = {}
        for i, label in enumerate(("summary", "full"), 1):
            block[label] = {
                "any": sum(row[i] > 0 for row in counts),
                "complete": sum(row[i] == row[0] for row in counts),
                "mean_recall": round(sum(row[i] / row[0] for row in counts) / len(counts), 6),
            }
        block["full_only"] = sum(a == 0 < b for _, a, b in counts)
        block["summary_only"] = sum(b == 0 < a for _, a, b in counts)
        result[str(k)] = block
    return result


def verify(folder, data=None):
    raw = (folder / "hits.tsv").read_bytes()
    rows = outcomes(raw)
    earlier = Path("artifacts/research/2026-12-15/body-pair-ranking/hits.tsv")
    prior = {line.split("\t")[0] for line in earlier.read_text(encoding="ascii").splitlines()[1:]}
    require(len(prior) == 8192 and prior.isdisjoint(rows), "Prior panel missing or overlapping")
    computed = {"requests": len(rows), "hits_sha256": hashlib.sha256(raw).hexdigest(), "cutoffs": scores(rows)}
    expected = json.loads((folder / "scores.json").read_bytes())
    require(json.dumps(computed, sort_keys=True) == json.dumps(expected, sort_keys=True), "Study results differ")
    if data is not None:
        require(replay(data) == raw, "Training replay differs")
    return computed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Directory with the pinned training files for full replay")
    args = parser.parse_args()
    print(json.dumps(verify(Path(__file__).parent, args.data), indent=2))
