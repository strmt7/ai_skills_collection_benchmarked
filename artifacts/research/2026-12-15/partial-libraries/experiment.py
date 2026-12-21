"""Reproduce the two partial-library panels from pinned SkillRet training data."""

from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import runpy
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

SIZE = 512
ROUNDS = ("development", "replication")
RANKER_SHA256 = "0ff80e42104d95a2c5bd7cd2cc0c78c1410fcee950f07b767d333849c8a10ea8"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def panels(inputs, data, source, report):
    metadata = {row["id"]: row["major"] for row in source["records"](data, "skills", inputs)}
    all_ids = sorted(metadata)
    if len(all_ids) != 10123:
        raise ValueError("Skill universe changed")
    by_category = defaultdict(list)
    for skill in all_ids:
        by_category[metadata[skill]].append(skill)
    requests = list(source["project"](data, inputs).items())
    queries = {}
    for number, name in enumerate(ROUNDS):
        batch = requests[4096 * number : 4096 * (number + 1)]
        encoded = "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in batch)
        if source["digest"](encoded) != report["rankings"][name]["requests"]:
            raise ValueError("Request projection changed")
        queries.update(batch[:SIZE])
    labels = defaultdict(set)
    for item in source["records"](data, "qrels", inputs):
        key = source["digest"](item["query_id"])
        if key in queries:
            skill = item["skill_id"]
            if item["relevance"] != 1 or skill not in metadata or skill in labels[key]:
                raise ValueError("Invalid training label")
            labels[key].add(skill)
    if len(queries) != 2 * SIZE or labels.keys() != queries.keys():
        raise ValueError("Request denominator changed")
    for number, (key, request) in enumerate(queries.items()):
        targets = labels[key]
        if not 1 <= len(targets) <= 3:
            raise ValueError("Unexpected number of labels")
        seed = hashlib.sha256((key + "/").encode())

        def ticket(identifier: str, prefix=seed) -> bytes:
            value = prefix.copy()
            value.update(identifier.encode())
            return value.digest()

        match = min(sorted(targets), key=ticket)
        pool = all_ids if number % 2 else by_category[metadata[match]]
        sample = heapq.nsmallest(35, (item for item in pool if item not in targets), key=ticket)
        if len(sample) != 35:
            raise ValueError("Insufficient distractors")
        yield key, request, sorted(sample[:34] + [match]), sorted(sample), match


def supported(tokenize, item, terms, pairs):
    name = set(tokenize(item.name))
    if len(terms) <= 3 and not name.isdisjoint(terms):
        return True
    if len(terms.intersection(name.union(tokenize(item.description)))) >= 2:
        return True
    return not pairs.isdisjoint(pairwise(tokenize(item.instructions)))


def predict(program, request, library):
    """Use only the request and its current panel. Do not pass an answer or variant."""
    tokens = program["_tokens"](request)
    terms, pairs = set(tokens), set(pairwise(tokens))
    ranking = program["rank_task"](library.values(), request)[:3]
    keep = [supported(program["_tokens"], library[key], terms, pairs) for key in ranking]
    return ranking, keep


def run(data: Path, ranker: Path, previous: Path, destination: Path) -> None:
    if digest(ranker) != RANKER_SHA256:
        raise ValueError("Use the pinned ranker")
    program = runpy.run_path(str(ranker))
    source = runpy.run_path(str(previous / "verify.py"))
    report = json.loads((previous / "results.json").read_bytes())
    inputs = report["inputs"]
    docs = {
        row["id"]: program["Document"](row["id"], row["name"], row["description"], row["skill_md"])
        for row in source["records"](data, "skills", inputs)
    }
    destination.mkdir()
    predictions = destination / "predictions.jsonl"
    with predictions.open("xb") as output, (destination / "targets.jsonl").open("xb") as targets:
        for index, (key, text, present, absent, target) in enumerate(panels(inputs, data, source, report), 1):
            pair = [predict(program, text, {k: docs[k] for k in group}) for group in (present, absent)]
            output.write((json.dumps([key, *pair]) + "\n").encode())
            targets.write((json.dumps([key, target]) + "\n").encode())
            if index % 256 == 0:
                print(index, "pairs", flush=True)
    bindings = {name: digest(destination / name) for name in ("predictions.jsonl", "targets.jsonl")}
    bindings.update(ranker=digest(ranker), experiment=digest(Path(__file__)), previous=digest(previous / "verify.py"))
    (destination / "bindings.json").write_bytes((json.dumps(bindings, indent=2) + "\n").encode())
    print(json.dumps(bindings))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Parent of the three pinned training folders")
    parser.add_argument("--output", type=Path, required=True, help="New private folder for unscored predictions")
    parser.add_argument("--ranker", type=Path, default=Path("tools/_package_ranking.py"))
    parser.add_argument("--previous", type=Path, default=Path(__file__).resolve().parent.parent / "body-pair-ranking")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    run(args.data, args.ranker, args.previous, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
