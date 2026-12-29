"""Replay two field fusion methods on a reserved SkillRet training sample."""

import argparse
import hashlib
import heapq
import json
import runpy
import sys
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
READER = HERE.parent.parent / "2026-12-28/split-requests/verify.py"
PANEL = 2048
METHODS = ("default", "reciprocal", "linear")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def reader():
    check(
        digest(READER.read_bytes()) == "b2724ee99de1bdac9cd37af11a0664b07faf8e38cedf8f1bed56059ed7d013ca",
        "Reader drift",
    )
    return runpy.run_path(str(READER))


def roster(path):
    raw = path.read_bytes()
    check(digest(raw) == reader()["NEXT"], "Unexpected training roster")
    keys = raw.decode("ascii").splitlines()
    check(len(set(keys)) == len(keys) == 15954, "Incomplete training roster")
    chosen = sorted(keys, key=lambda key: digest(("field-fusion-v1/" + key).encode()))[: 2 * PANEL]
    retired = set(chosen)
    return chosen, "".join(k + "\n" for k in keys if k not in retired).encode()


def ranked(scores, limit=3):
    return heapq.nsmallest(limit, scores, key=lambda key: (-scores[key], key))


def choices(index, words):
    scope = index._summary.scores(words, phrases=True)
    full = index._full.scores(words, phrases=False)
    for key, score in index._body.scores(words, index._norms).items():
        full[key] += score
    reciprocal: defaultdict[str, float] = defaultdict(float)
    linear: defaultdict[str, float] = defaultdict(float)
    for view in (scope, full):
        if view:
            peak = max(view.values())
            for key, score in view.items():
                linear[key] += score / peak
            for pos, key in enumerate(ranked(view, 50), 1):
                reciprocal[key] += 1 / (60 + pos)
    baseline = index.rank(words)[:3]
    overlap = index.explain(words, baseline)
    return baseline, ranked(reciprocal), ranked(linear), [bool(overlap[key]["scope"]) for key in baseline]


def predict(data, keys):
    study = reader()
    source = Path("tools/_package_ranking.py").resolve()
    check(digest(source.read_bytes()) == study["RANKER"], "Ranker drift")
    sys.path.insert(0, str(source.parent))
    try:
        import _package_ranking as rank
    finally:
        sys.path.pop(0)
    check(Path(rank.__file__).resolve() == source, "Wrong ranker")
    requests = {}
    terms: set[str | tuple[str, str]] = set()
    selected = set(keys)
    for row in study["records"](data, "queries"):
        key = study["digest"](row["id"])
        if key in selected:
            check(key not in requests, "Duplicate query")
            words = rank._tokens(row["query"])
            requests[key] = words
            terms.update(words)
            terms.update(pairwise(words))
    check(requests.keys() == selected, "Missing query")
    guides = (
        rank.Document(s["id"], s["name"], s["description"], s["skill_md"]) for s in study["records"](data, "skills")
    )
    index = rank._Ranking(guides, terms)
    check(len(index._full.lengths) == 10123, "Wrong guide library")
    return {key: choices(index, requests[key]) for key in keys}


PLAN = "fc0545bb1e1c457381ca108d9b3f0ce65b698e29b4c9c2f79ec79a07ba647525"
ASSIGNMENT = "577cc5c981c88e15edaeaaae230209e8309fb3ef8cdc29298d5fbeb8a462c60c"
NEXT = "3e827eea39677d3152a3583c5e5d76236f90672c03854097c03e2006032bcace"
ORDERS = "252574b723505cc5a013c36fe94e1b3211ca2ffeeca6ed8ca6e3d72e4100b62b"


def preview(name, relevant, groups, group):
    if name is None:
        return "absent"
    if name in relevant:
        return "hit"
    return "unjudged_with_label_available" if group(name) in groups else "unjudged_without_label_available"


def grade(data, predictions):
    check(digest(encode(predictions)) == ORDERS, "Prediction drift")
    study = reader()
    group = study["group"]
    labels: dict[str, set[str]] = {key: set() for key in predictions}
    for row in study["records"](data, "qrels"):
        key = study["digest"](row["query_id"])
        if key in labels:
            skill = row["skill_id"]
            check(row["relevance"] == 1 and skill not in labels[key], "Unexpected label")
            labels[key].add(skill)
    rows = []
    for key, (baseline, reciprocal, linear, scope) in predictions.items():
        relevant = labels[key]
        check(relevant, "Unlabeled request")
        groups = {group(name) for name in relevant}
        flags = {}
        for method, order in zip(METHODS, (baseline, reciprocal, linear), strict=True):
            flags[method] = {
                "top_one": bool(relevant.intersection(order[:1])),
                "any_three": bool(relevant.intersection(order)),
                "all_three": relevant.issubset(order),
            }
        winner = baseline[0] if baseline and scope[0] else None
        second = None
        if len(baseline) > 1 and scope[1] and group(baseline[0]) != group(baseline[1]):
            second = baseline[1]
        agreement = reciprocal[:1] == linear[:1]
        corroborated = second if agreement and reciprocal[:1] == [second] else None
        retained = agreement and reciprocal[:1] == [winner]
        rows.append(
            (
                flags,
                len(groups),
                winner in relevant and not retained,
                [preview(name, relevant, groups, group) for name in (winner, second, corroborated)],
            )
        )
    return rows


def summary(rows):
    methods = {}
    base = "default"
    for method in METHODS:
        scores = {}
        for metric in ("top_one", "any_three", "all_three"):
            comparisons = [(f[base][metric], f[method][metric]) for f, *_ in rows]
            scores[metric] = {
                "hits": sum(b for _, b in comparisons),
                "gained": sum(b and not a for a, b in comparisons),
                "lost": sum(a and not b for a, b in comparisons),
            }
        methods[method] = scores
    for method, scores in methods.items():
        if method != base:
            scores["screen_passed"] = (
                100 * (scores["top_one"]["hits"] - methods[base]["top_one"]["hits"]) >= len(rows)
                and scores["all_three"]["hits"] >= methods[base]["all_three"]["hits"]
            )

    available = sum(count for _, count, _, _ in rows)
    decisions = {}
    remaining = available
    for i, method in enumerate(("winner", "runner_up", "corroborated")):
        selected = [outcomes[i] for *_, outcomes in rows]
        offers = len(selected) - selected.count("absent")
        hits = selected.count("hit")
        missing = selected.count("unjudged_without_label_available")
        decisions[method] = dict(offers=offers, labeled=hits, unjudged=offers - hits, no_label_available=missing)
        abstentions = remaining - (offers - missing)
        decisions[method]["abstentions_with_label_after"] = abstentions
        if method == "winner":
            remaining = abstentions
    extra = decisions["runner_up"]
    strict = decisions["corroborated"]
    return dict(
        requests=len(rows),
        rankings=methods,
        availability_conditions=len(rows) * 12,
        conditions_with_labels=available,
        previews=decisions,
        lost_labeled_winners_if_agreement_required=sum(lost for _, _, lost, _ in rows),
        extra_preview_screen_passed=(
            strict["offers"] >= 50
            and strict["labeled"] > strict["unjudged"]
            and strict["labeled"] * extra["offers"] > extra["labeled"] * strict["offers"]
        ),
    )


def replay(data, path):
    check(digest((HERE / "study.md").read_bytes()) == PLAN, "Protocol drift")
    keys, rest = roster(path)
    check(digest(encode(keys)) == ASSIGNMENT and digest(rest) == NEXT, "Assignment drift")
    rows = grade(data, predict(data, keys))
    return {"first": summary(rows[:PANEL]), "second": summary(rows[PANEL:]), "combined": summary(rows)}, rest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True, help="15,954-ID export from split-requests")
    parser.add_argument("--data", type=Path, help="Replay from the pinned SkillRet training root")
    parser.add_argument("--export-remaining", type=Path, help="New private file for the remaining IDs")
    args = parser.parse_args()
    if not (args.data or args.export_remaining):
        parser.error("Provide --data or --export-remaining")
    if args.data:
        results, rest = replay(args.data, args.roster)
        check(results == json.loads((HERE / "results.json").read_bytes()), "Result drift")
        print(json.dumps(results, indent=2))
    else:
        keys, rest = roster(args.roster)
        check(digest(encode(keys)) == ASSIGNMENT and digest(rest) == NEXT, "Assignment drift")
    if args.export_remaining:
        with args.export_remaining.open("xb") as stream:
            stream.write(rest)


if __name__ == "__main__":
    main()
