"""Replay a caller-selected language filter on both published SkillRet training panels."""

import argparse
import hashlib
import json
import runpy
import sys
from collections import defaultdict
from pathlib import Path

BASE = Path("artifacts/research/2026-12-26/retrieval-tradeoffs")
LANGUAGES = ["python", "javascript", "typescript", "go", "ruby", "rust", "java", "swift", "kotlin", "c++", "c#"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def replay(data):
    script = BASE / "verify.py"
    digest = hashlib.sha256(script.read_bytes()).hexdigest()
    require(digest == "c4c61c2f7d061cadc056a7a80136ed42b247d661aff65f54a9c929bfe8485221", "Changed panel reader")
    panels = runpy.run_path(str(script))
    study = panels["load_study"]()
    sys.path.insert(0, str(Path("tools").resolve()))
    try:
        from _installed_search import TaskBatch, _scope_terms
        from _package_ranking import Document, _tokens
    finally:
        sys.path.pop(0)

    grouped = defaultdict(dict)
    controls = {}
    prior = panels["prior_ids"]()
    result = {}
    for number, name in enumerate(("exploration", "confirmation")):
        tasks = panels["select"](study, data, prior, number)
        table = (BASE / (name + ".tsv")).read_bytes()
        require(hashlib.sha256(table).hexdigest() == panels["HITS"][number], "Changed control")
        rows = [line.split("\t") for line in table.decode().splitlines()[1:]]
        require(len(tasks) == 4096 and [key[:16] for key in tasks] == [row[0] for row in rows], "Roster drift")
        prior.update(key[:16] for key in tasks)
        result[name] = {"screened": len(tasks), "none": 0, "multiple": 0}
        for (key, text), (_, n, mask, _) in zip(tasks.items(), rows, strict=True):
            terms = set(LANGUAGES).intersection(_tokens(text))
            if len(terms) != 1:
                result[name]["multiple" if terms else "none"] += 1
                continue
            grouped[terms.pop()][key] = text
            controls[key] = (name, int(n), mask)

    docs = [
        Document(row["id"], row["name"], row["description"], row["skill_md"])
        for row in study["records"](data, "skills")
    ]
    require(len(docs) == 10123, "Incomplete library")
    headings = {doc.identifier: set(_tokens(doc.name + " " + doc.description)) for doc in docs}
    predictions = {}
    for language, texts in sorted(grouped.items()):
        terms = _scope_terms((language,))
        queries = tuple(texts.values())
        baseline = TaskBatch(docs, queries).rank(varied=False)
        narrowed = TaskBatch(docs, queries, required_scope=terms).rank(varied=False)
        for key, first, second in zip(texts, baseline, narrowed, strict=True):
            require(second == [item for item in first if language in headings[item]], "Unexpected ranking change")
            predictions[key] = (language, first[:9], second[:9])
    require(set(predictions) == set(controls), "Missing prediction")
    truth = {key: set() for key in predictions}
    for row in study["records"](data, "qrels"):
        key = study["digest"](row["query_id"])
        if key in truth:
            skill = row["skill_id"]
            require(row["relevance"] == 1 and skill not in truth[key], "Invalid label")
            truth[key].add(skill)

    for name, summary in result.items():
        pairs = {}
        fourth = {}
        counts = dict.fromkeys(LANGUAGES, 0)
        for key, (panel, n, mask) in controls.items():
            if panel != name:
                continue
            term, original, filtered = predictions[key]
            counts[term] += 1
            hits = [
                "".join("1" if item in truth[key] else "0" for item in order) or "-" for order in (original, filtered)
            ]
            require(n == len(truth[key]) and mask == hits[0], "Control outcome drift")
            pairs[key] = (n, *hits)
            # Follow-up sensitivity check. Keep three previews and compare equal budgets of four.
            extra = next((item for item in filtered if item not in original[:3]), None)
            require(len(original) >= 4 and extra is not None, "Missing fourth preview")
            fourth[key] = (n, hits[0][:4], hits[0][:3] + ("1" if extra in truth[key] else "0"))
        summary.update(selected=len(pairs), languages=counts, empty=sum(b == "-" for _, _, b in pairs.values()))
        for k in (1, 3):
            values = panels["compare"](pairs, k)
            values["filtered"] = values.pop("varied")
            summary[f"top_{k}"] = values
        values = panels["compare"](fourth, 4)
        values["three_plus_one"] = values.pop("varied")
        summary["fourth_preview"] = values
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Local SkillRet training directory")
    args = parser.parse_args()
    measured = replay(args.data)
    expected = json.loads(Path(__file__).with_name("results.json").read_bytes())
    require(measured == expected, "Language filter results differ")
    print(json.dumps(measured, indent=2))
