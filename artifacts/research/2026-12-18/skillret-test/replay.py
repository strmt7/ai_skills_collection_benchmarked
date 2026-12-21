"""Replay from pinned local inputs. Run only with the reviewed publisher evaluator."""

import ast
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(sys.argv[2])
HASHES = {
    "eval.py": "3f29deac3b84e77abdf3335df07d33ab23d96a1d4bcbc50df5dcecfba28df25e",
    "tools/_package_ranking.py": "7d34baefae19c2e4b4822eafed2ee803d586ed3d9cad41a1b019130caff524f7",
    "data/queries/test.jsonl": "4d07a35f40e597f8468c6dab480c95a1f9b40ecbde80274081ba2e7c643d0f6d",
    "data/skills/test.jsonl": "1960453e422e4ba01977197580934ca3c02b2ac302dfa9c0d074707d961b7c81",
    "data/qrels/test.jsonl": "edbfae0b8109de460d54e27e6235b1b47316f34956744db0571ad1b4ddb860af",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified(path):
    data = (Path(path) if path.startswith("tools/") else ROOT / path).read_bytes()
    if digest(data) != HASHES[path]:
        raise ValueError(path)
    return data


def rows(kind):
    return map(json.loads, verified(f"data/{kind}/test.jsonl").splitlines())


def project(kind, keys):
    return [{key: row[key] for key in keys.split()} for row in rows(kind)]


def publisher(names, **bindings):
    module = ast.parse(verified("eval.py"))
    module.body = [f for f in module.body if isinstance(f, ast.FunctionDef) and f.name in names.split()]
    bindings.update(Dict=dict, Tuple=tuple, RERANK_TOP_K=20)
    exec(compile(module, "eval.py", "exec"), bindings)
    return bindings


def predict(method):
    queries = project("queries", "id query")
    skills = project("skills", "id name description skill_md")
    if method == "bm25":
        sources = {"queries": queries, "skills": skills}
        functions = publisher(
            "load_corpus load_queries eval_bm25 _embedding_text_for_skill build_skill_text",
            _load_hf_dataset=lambda kind, **kw: sources[kind],
            tqdm=lambda items, **kw: items,
            _build_qrels=lambda *args: None,
            trec_eval=lambda **kw: kw["results"],
        )
        results = functions["eval_bm25"](top_k=20)["test"]
    else:
        verified("tools/_package_ranking.py")
        sys.path.insert(0, str(Path("tools").resolve()))
        from _package_ranking import Document, TaskIndex

        index = TaskIndex(
            Document(
                s["id"],
                s["name"],
                s["description"],
                s["skill_md"] if (s["skill_md"] or "").strip() else s["description"],
            )
            for s in skills
        )
        results = {q["id"]: {key: 20 - i for i, key in enumerate(index.rank(q["query"])[:20])} for q in queries}
    raw = json.dumps(results, sort_keys=True, allow_nan=False).encode()
    (ROOT / f"{method}.json").write_bytes(raw)
    print(method, len(results), digest(raw))


if __name__ == "__main__" and sys.argv[1] in ("bm25", "collection"):
    predict(sys.argv[1])


def grade():
    import pytrec_eval
    from verify import summarize

    queries = list(rows("queries"))
    corpus = {s["id"] for s in rows("skills")}
    qrels = {q["id"]: {} for q in queries}
    if (len(queries), len(qrels), len(corpus)) != (4392, 4392, 6006):
        raise ValueError("input cardinality")
    for row in rows("qrels"):
        labels = qrels[row["query_id"]]
        key = row["skill_id"]
        if row["relevance"] != 1 or key not in corpus or key in labels:
            raise ValueError("invalid relevance")
        labels[key] = 1
    scorer = publisher("trec_eval", pytrec_eval=pytrec_eval)["trec_eval"]
    methods = {}
    ranks = []
    for method in ("bm25", "collection"):
        raw = (ROOT / f"{method}.json").read_bytes()
        predictions = json.loads(raw)
        if predictions.keys() != qrels.keys():
            raise ValueError("incomplete predictions")
        masks = {}
        for qid, scores in predictions.items():
            if (
                len(scores) > 20
                or not corpus.issuperset(scores)
                or any(not 0 < x < float("inf") for x in scores.values())
            ):
                raise ValueError("bad ranking")
            order = sorted(scores, key=lambda key: (scores[key], key), reverse=True)
            masks[qid] = sum(1 << i for i, key in enumerate(order[:15]) if key in qrels[qid])
        ranks.append(masks)
        methods[method] = {"sha256": digest(raw), "scores": scorer(qrels, predictions)}
    lines = []
    for q in queries:
        key = q["id"]
        if not q["original_id"] or set(q["skill_ids"]) != qrels[key].keys() or q["k"] != len(qrels[key]):
            raise ValueError("label disagreement")
        lines.append(
            "\t".join(
                [
                    digest(key.encode()),
                    digest(q["original_id"].encode()),
                    str(q["k"]),
                    str(ranks[0][key]),
                    str(ranks[1][key]),
                ]
            )
        )
    hits = ("\n".join(lines) + "\n").encode()
    report = summarize(hits)
    for name, value in methods.items():
        if report[name] != value["scores"]:
            raise ValueError((name, report[name], value["scores"]))
    (ROOT / "hits.tsv").write_bytes(hits)
    (ROOT / "scores.json").write_bytes(
        (
            json.dumps(dict(inputs=HASHES, methods=methods, hits_sha256=digest(hits), summary=report), indent=2) + "\n"
        ).encode()
    )


if __name__ == "__main__" and sys.argv[1] == "grade":
    grade()
