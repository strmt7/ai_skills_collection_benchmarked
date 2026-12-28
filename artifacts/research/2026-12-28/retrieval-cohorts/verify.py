"""Reconstruct prior SkillRet exposure and replay catalog rankings by request family."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
ROOT = BASE.parents[1]
TRANSFER = HERE.parent / "skillret-transfer/results.json"
ROSTERS = (
    "2026-12-14/skillret-discovery/pilot.tsv",
    "2026-12-14/skillret-discovery/transfer.tsv",
    "2026-12-15/installed-skill-search/hits.tsv",
    "2026-12-15/body-pair-ranking/hits.tsv",
    "2026-12-15/window-retrieval/hits.tsv",
    "2026-12-20/retrieval-depth/hits.tsv",
    "2026-12-26/retrieval-tradeoffs/exploration.tsv",
    "2026-12-26/retrieval-tradeoffs/confirmation.tsv",
    "2026-12-28/sparse-retrieval/hits.tsv",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_prior():
    history = set()
    for name in ROSTERS:
        header, *rows = (BASE / name).read_text("ascii").splitlines()
        if header.split("\t")[0] not in {"query", "query_hash"}:
            raise ValueError(f"Unknown roster format in {name}")
        for row in rows:
            key = row.split("\t")[0]
            if len(key) != 16 or key in history:
                raise ValueError(f"Invalid or duplicate historical identity in {name}")
            history.add(key)
    return history


def records(data, kind, expected):
    with (data / kind / "train.jsonl").open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected[kind]:
            raise ValueError(f"Changed training file for {kind}")
        stream.seek(0)
        for line in stream:
            yield json.loads(line)


def targets(data, study):
    """Reconstruct the original retrospective subset. Never use relevance for later selection."""
    from subprocess import check_output

    catalog = json.loads(
        check_output(["git", "show", study["revision"] + ":data/skills_catalog.json"], cwd=ROOT, timeout=60)
    )
    lookup = {item["skill_file_sha256"]: item["id"] for item in catalog if item["id"] in study["matched_labels"]}
    matches = {}
    for item in records(data, "skills", study["inputs"]):
        fingerprint = digest(item["skill_md"].replace("\r\n", "\n").encode())
        if fingerprint in lookup:
            matches[item["id"]] = lookup[fingerprint]
    if len(matches) != study["matching_documents"] or set(matches.values()) != set(study["matched_labels"]):
        raise ValueError("Skill identity drift")
    result = {}
    for row in records(data, "qrels", study["inputs"]):
        if row["skill_id"] in matches:
            if row["relevance"] != 1 or row["query_id"] in result:
                raise ValueError("Expected one mapped label per study request")
            result[row["query_id"]] = matches[row["skill_id"]]
    if len(result) != study["queries"]:
        raise ValueError("Request membership drift")
    return result


def rankings(study, requests):
    from package_skills import find

    ordered = []
    items = sorted(requests.items())
    for start in range(0, len(items), 8):
        batch = items[start : start + 8]
        texts = [text for _, text in batch]
        page = find(ROOT, texts[0], also=tuple(texts[1:]), tree=study["tree"], task=True, limit=5)
        for (name, _), result in zip(batch, page.get("pages", [page]), strict=True):
            ordered.append([digest(name.encode()), [match["id"] for match in result["matches"]]])
    if digest(json.dumps(ordered, separators=(",", ":")).encode()) != study["ranking_digest"]:
        raise ValueError("Ranking drift")
    return dict(ordered)


def roster(keys):
    return "".join(k + "\n" for k in sorted(keys)).encode("ascii")


def run(data):
    from _retrieval_cohorts import Request, cohort

    study = json.loads(TRANSFER.read_bytes())
    rows = [Request(r["id"], r["original_id"], r["query"]) for r in records(data, "queries", study["inputs"])]
    prior = read_prior()
    before = cohort(rows, prior)
    labels = targets(data, study)
    ranked = rankings(study, {row.id: row.query for row in rows if row.id in labels})
    after = cohort(rows, prior | set(ranked))
    if not set(ranked) <= after.exposed or after.representatives & before.exposed:
        raise ValueError("A previous request could reenter the sample")

    def hits(members):
        positions = []
        families = set()
        for row in rows:
            key = digest(row.id.encode())
            if key in members:
                families.add(row.original_id)
                positions.append(next((i for i, guide in enumerate(ranked[key], 1) if guide == labels[row.id]), 6))
        return {
            "requests": len(positions),
            "families": len(families),
            **{f"top_{k}": sum(i <= k for i in positions) for k in (1, 3, 5)},
        }

    def inventory(keys):
        return {"count": len(keys), "sha256": digest(roster(keys))}

    direct = {key for key in ranked if key[:16] in prior}
    summary = {
        "previous": inventory(prior),
        "previous_exposed": inventory(before.exposed),
        "catalog_study": inventory(ranked),
        "same_id": hits(direct),
        "related_only": hits((ranked.keys() & before.exposed) - direct),
        "separate": hits(ranked.keys() - before.exposed),
        "combined_exposed": inventory(after.exposed),
        "remaining_representatives": inventory(after.representatives),
    }
    for metric in ("top_1", "top_3", "top_5"):
        if sum(summary[group][metric] for group in ("same_id", "related_only", "separate")) != sum(
            counts[metric] for counts in study["matched_labels"].values()
        ):
            raise ValueError("Subgroups do not reproduce the original results")
    return summary, roster(after.representatives)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Pinned training root")
    parser.add_argument("--export-ids", type=Path, help="New local file for eligible request ID hashes only")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "tools"))
    observed, ids = run(args.data)
    if observed != json.loads((HERE / "results.json").read_bytes()):
        raise SystemExit("SkillRet exposure or outcome drift")
    if args.export_ids:
        with args.export_ids.open("xb") as stream:
            stream.write(ids)
    print(json.dumps(observed, indent=2))


if __name__ == "__main__":
    main()
