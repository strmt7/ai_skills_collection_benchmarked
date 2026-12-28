"""Replay SkillRet labels that map to identical original catalog instructions."""

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path.cwd()
REVISION = "1cd09d56d83345fcb9d0c719667483bb7e9e673f"
STUDY = "artifacts/research/2026-12-15/body-pair-ranking/results.json"
HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def instructions(data):
    return digest(data.replace(b"\r\n", b"\n"))


def records(data, kind, expected):
    with (data / kind / "train.jsonl").open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected[kind]:
            raise ValueError(f"{kind} differs from the pinned training input")
        stream.seek(0)
        for line in stream:
            yield json.loads(line)


def git(*args):
    return subprocess.check_output(["git", "-c", "core.longpaths=true", *args], cwd=ROOT, timeout=60)


def replay(data):
    from package_skills import find

    tree = git("rev-parse", REVISION + "^{tree}").decode().strip()
    inputs = json.loads(git("show", REVISION + ":" + STUDY))["inputs"]
    catalog = json.loads(git("show", REVISION + ":data/skills_catalog.json"))
    by_digest = defaultdict(list)
    paths = {entry["id"]: entry["mirrored_path"] + "/SKILL.md" for entry in catalog}
    for entry in catalog:
        by_digest[entry["skill_file_sha256"]].append(entry["id"])

    matches = {}
    external = 0
    for row in records(data, "skills", inputs):
        external += 1
        ids = by_digest.get(instructions(row["skill_md"].encode()))
        if ids:
            if len(ids) != 1 or row["id"] in matches:
                raise ValueError("Ambiguous instruction identity")
            identity = ids[0]
            raw = git("show", REVISION + ":" + paths[identity])
            if instructions(raw) != instructions(row["skill_md"].encode()):
                raise ValueError("Catalog digest does not identify the original text")
            matches[row["id"]] = identity
    if len(set(matches.values())) != len(matches):
        raise ValueError("Repeated external document for one catalog skill")

    labels = defaultdict(set)
    totals = Counter()
    for row in records(data, "qrels", inputs):
        if row["relevance"] != 1:
            raise ValueError("Expected positive relevance labels")
        query = row["query_id"]
        totals[query] += 1
        if row["skill_id"] in matches:
            labels[query].add(matches[row["skill_id"]])
    selected = {}
    for row in records(data, "queries", inputs):
        if row["id"] in labels:
            if row["id"] in selected:
                raise ValueError("Duplicate query")
            selected[row["id"]] = row
    if not labels or selected.keys() != labels.keys():
        raise ValueError("Incomplete query population")

    counts = {name: Counter() for name in sorted(matches.values())}
    rankings = []
    queries = sorted(selected)
    for start in range(0, len(queries), 8):
        batch = queries[start : start + 8]
        texts = [selected[key]["query"] for key in batch]
        result = find(ROOT, texts[0], also=tuple(texts[1:]), tree=tree, task=True, limit=5)
        for key, page in zip(batch, result.get("pages", [result]), strict=True):
            ids = [row["id"] for row in page["matches"]]
            rankings.append([digest(key.encode()), ids])
            for target in labels[key]:
                counts[target]["labels"] += 1
                for cut in (1, 3, 5):
                    counts[target][f"top_{cut}"] += int(target in ids[:cut])
    return {
        "revision": REVISION,
        "tree": tree,
        "inputs": inputs,
        "catalog_skills": len(catalog),
        "external_skills": external,
        "matching_documents": len(matches),
        "queries": len(selected),
        "original_ids": len({row["original_id"] for row in selected.values()}),
        "partially_mapped_queries": sum(totals[key] != len(labels[key]) for key in selected),
        "ranking_digest": digest(json.dumps(rankings, separators=(",", ":")).encode()),
        "matched_labels": counts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "tools"))
    result = replay(args.data)
    if result != json.loads((HERE / "results.json").read_bytes()):
        raise SystemExit("SkillRet replay differs from the recorded results")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
