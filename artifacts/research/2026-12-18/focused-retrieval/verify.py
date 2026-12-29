"""Check the recorded SkillRet comparison, optionally replaying all training requests."""

import argparse
import json
import runpy
import statistics
import sys
import tempfile
from itertools import pairwise
from pathlib import Path

w = Path(__file__).resolve().parent
study = Path("artifacts/research/2026-12-15/body-pair-ranking")
v = runpy.run_path(str(study / "verify.py"))
require = v["require"]


def replay(data, output):
    sys.path.insert(0, str(Path.cwd() / "tools"))
    import _package_ranking as r
    from _installed_search import _focused

    folder = study
    report = json.loads((study / "results.json").read_bytes())
    inputs = report["inputs"]
    queries = v["project"](data, inputs)
    original = v["outcomes"](folder / "hits.tsv")
    require(v["file_digest"](folder / "hits.tsv") == report["hits_sha256"], "prior evidence")
    require([k[:16] for k in queries] == list(original), "order")
    terms: set[str | tuple[str, str]] = set()
    for query in queries.values():
        words = r._tokens(query)
        terms.update(words)
        terms.update(pairwise(words))
    print("queries", len(queries), "selected terms", len(terms), flush=True)

    def docs():
        for row in v["records"](data, "skills", inputs):
            yield r.Document(row["id"], row["name"], row["description"], row["skill_md"])

    index = r._Ranking(docs(), terms)
    print("docs", len(index._full.lengths), flush=True)
    del terms
    rows = []
    for num, (key, text) in enumerate(queries.items(), 1):
        words = r._tokens(text)
        order = index.rank(words)
        overlap = index.explain(words, order)
        focus = [s for s in order if _focused(overlap[s])]
        rows.append((key, order[:10], focus[:10]))
        if num % 1024 == 0:
            print("ranked", num, flush=True)
    del index
    truth: dict[str, set[str]] = {key: set() for key in queries}
    for row in v["records"](data, "qrels", inputs):
        key = v["digest"](row["query_id"])
        if key in truth:
            require(row["relevance"] == 1 and row["skill_id"] not in truth[key], "labels")
            truth[key].add(row["skill_id"])

    def mask(key, ranked):
        return sum(1 << n for n, s in enumerate(ranked) if s in truth[key])

    with output.open("x", encoding="utf-8", newline="\n") as f:
        f.write("hash\trelevant\tdefault\tfocused\treturned_default\treturned_focused\n")
        for key, a, b in rows:
            print(key[:16], len(truth[key]), mask(key, a), mask(key, b), len(a), len(b), file=f, sep="\t")

    require(output.read_bytes() == (w / "hits.tsv").read_bytes(), "Recomputed retrieval differs")


def verify():
    previous = v["outcomes"](study / "hits.tsv")
    rows = {}
    lines = (w / "hits.tsv").read_text("utf-8").splitlines()
    require(
        lines[0].split() == ["hash", "relevant", "default", "focused", "returned_default", "returned_focused"], "fields"
    )
    for s in lines[1:]:
        key, *fields = s.split("\t")
        n, a, b, x, y = map(int, fields)
        require(
            key not in rows
            and 0 <= y <= x <= 10
            and 1 <= n <= 3
            and 0 <= a < 2**x
            and 0 <= b < 2**y
            and max(a.bit_count(), b.bit_count()) <= n,
            "invalid outcome",
        )
        require((n, a) == (previous[key][0], previous[key][2]), "published baseline mismatch")
        rows[key] = (n, a, b, x, y)
    require(list(rows) == list(previous), "roster")

    def metrics(sample, k):
        result = {}
        for slot, label in [(1, "default"), (2, "focused")]:
            measures, _ = v["metrics"](sample, k, slot)
            measures["empty"] = sum(row[slot + 2] == 0 for row in sample)
            measures["avg_returned"] = round(statistics.mean(min(row[slot + 2], k) for row in sample), 6)
            result[label] = measures
        mask = (1 << k) - 1
        result.update(
            retained=sum(bool(a & mask) and bool(b & mask) for n, a, b, x, y in sample),
            gained=sum(not a & mask and bool(b & mask) for n, a, b, x, y in sample),
            lost=sum(bool(a & mask) and not b & mask for n, a, b, x, y in sample),
        )
        return result

    values = list(rows.values())
    result = {
        k: {str(limit): metrics(sample, limit) for limit in (3, 5)}
        for k, sample in [("all", values), ("development", values[:4096]), ("replication", values[4096:])]
    }
    result["files"] = {
        p.as_posix(): v["file_digest"](p)
        for p in (
            study / "hits.tsv",
            study / "verify.py",
            Path("tools/_package_ranking.py"),
            Path("tools/_installed_search.py"),
        )
    }
    result["outcome_sha256"] = v["file_digest"](w / "hits.tsv")

    # Keep the original study immutable. Check the launcher separately because
    # later builds can reproduce the same rankings with different CLI options.
    scores = w / "scores.json"
    require(
        v["file_digest"](scores) == "f1da252c6c6e4c922889a0715cb1f61e42da9c1bb83f4ebfb6335ab4df76a622",
        "Original scores changed",
    )
    expected = json.loads(scores.read_bytes())
    launcher = "tools/_installed_search.py"
    builds = {
        expected["files"].pop(launcher),
        "068b1e189e0c58f828e8cf9b2aaa1d6552930e51594dcae0a52eaa9f521199b2",
        "68da72106f2aceb4cbfc9599db857c0c729884ae64e2a0e15d94f24665948d84",
        "df9d983e40e04bc3089616927282c4007673b1cc5a5d6f4c68383e1ce2db2181",
        "cd0233730e31aa9912a13e5d4263c8b9f1ccdf3b7ced7bff80915a6b36d56272",
        "dfc8d8ba003e1921bc501c03e1b2809a3e52251e47f0c3c69f06f0d2901ad50c",
        "baf1abe9391cb5b4ef18d45dea19ba1f5f9659797ad9c7bb99cc73cfcb249676",
        "7e0f299c3411277804b044b8b8d27472d854377e4b1e30ab2ea663aafa701174",
        "d315d0b3bf5b6bc600e60ab3b3c56a5e16935591d457ff13d72bf59ed070181d",
        "befae2dcca3d426d600b20aedaf144490ddeaf0200063b877f012d4314045778",
        "69e6b26ce367e3d55c5b8f3c02cd91632d9a69e619ca33884e09f8afa8c88dea",
        "d5abe9eb0a87814075d46d2d889ed7691ecfbe6bc93bb1c0981e3d6f8e508e40",
        "3d71078395f869135eb65f2281dd78f4c6576eca66180bbf1627cf2637745c56",
    }
    require(result["files"].pop(launcher) in builds, "Unverified search launcher")
    require(json.dumps(result, sort_keys=True) == json.dumps(expected, sort_keys=True), "Retrieval evidence changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Directory containing SkillRet training inputs")
    args = parser.parse_args()
    verify()
    if args.data:
        with tempfile.TemporaryDirectory() as temp:
            replay(args.data, Path(temp) / "recomputed.tsv")
    print("Verified 8,192 paired requests. Full ranking replay:", args.data is not None)


if __name__ == "__main__":
    main()
