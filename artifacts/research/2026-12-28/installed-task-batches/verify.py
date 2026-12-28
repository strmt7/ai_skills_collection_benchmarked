"""Replay discovery on earlier development inputs without calling a model or loading a guide into one."""

import argparse
import hashlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "tools"))

import _installed_search as lookup
import package_skills as packages
import verify_muse_inputs as frozen

ROOT = Path.cwd()
REVISION = "2596f7ed85e9b0b32428ca9a512d8480a0a33df9"
MANIFEST = "9b2e0d3909b31a9cc3c387f790f35a8bf9681621c208eaf26d2073911e730a4c"
ACTIONS = ["read-code", "edit-code", "read-tests", "run-tests"]


def population(args):
    """Load only the previously selected public development queries."""
    groups = {}
    for study, folder in (
        ("python", args.evalplus),
        ("python-transfer", args.evalplus),
        ("bigcodebench", args.bigcodebench),
        ("ifeval", args.ifeval),
        ("ifeval-followup", args.ifeval),
    ):
        prompts, guide = frozen.inputs(study, folder)
        if frozen.fingerprint(prompts, guide) != frozen.EXPECTED[study]:
            raise ValueError(f"Different assignments for {study}")
        groups[study] = [
            text if study.startswith("ifeval") else text.removeprefix(frozen.coding.PREFIX) for text, _ in prompts
        ]
    for study, folder in (("aime25", args.aime25), ("aime26", args.aime26)):
        name, _, files = frozen.math.sources(study)
        groups[study] = [row["problem"] for row in frozen.math.frame(frozen.pinned(folder / name, files[name]))]
    if sum(map(len, groups.values())) != 180 or len({q for texts in groups.values() for q in texts}) != 180:
        raise ValueError("Incomplete or repeated development queries")
    return groups


def reconstruct(folder):
    """Rebuild the previous development library without running its bundled code."""
    archive = folder / "library.zip"
    ids, _ = packages._portable_selection(packages._read_manifest(ROOT, REVISION))
    packages._render_layout(ROOT, REVISION, ids, archive, linux_cocoindex=False, maintained=True, library=True)
    root = folder / "library"
    packages.extract(archive, root)
    frozen.pinned(root / "package-manifest.json", MANIFEST)
    return root


def reasons(root):
    """Distinguish missing declarations from actions outside the declared permission set."""
    manifest = json.loads((root / "package-manifest.json").read_bytes())
    mapping = {}
    for key, row in lookup.entries(manifest).items():
        allowed, counts = lookup.eligible(root, manifest, {key: row}, set(ACTIONS))
        if len(allowed) + sum(counts.values()) != 1:
            raise ValueError("Ambiguous guide eligibility")
        mapping[key] = "eligible" if allowed else next(k for k, n in counts.items() if n)
    return mapping


def diagnose(root, groups):
    """Count first decisions and bind the complete ordered pages without printing queries."""
    status = reasons(root)
    rows = []
    summary = {}
    for name, queries in groups.items():
        counts = Counter()
        for start in range(0, len(queries), 8):
            batch = queries[start : start + 8]
            first = lookup.search(root, batch[0], also=tuple(batch[1:]), exact=False, limit=1, details=True)
            result = lookup.search(
                root, batch[0], also=tuple(batch[1:]), exact=False, limit=1, details=True, can=ACTIONS, recommend=True
            )
            for query, ranking, page in zip(
                batch, first.get("pages", [first]), result.get("pages", [result]), strict=True
            ):
                decision = page["decision"]
                if decision == "unavailable":
                    decision = status[ranking["matches"][0]["id"]]
                if decision == "candidate" and page["matches"][0]["id"] != ranking["matches"][0]["id"]:
                    raise ValueError("A substitute was recommended")
                counts[decision] += 1
                rows.append([name, hashlib.sha256(query.encode()).hexdigest(), page])
        summary[name] = dict(counts)
    encoded = (json.dumps(rows, ensure_ascii=False, indent=2) + "\n").encode()
    return {
        "actions": ACTIONS,
        "queries": len(rows),
        "outcome_sha256": hashlib.sha256(encoded).hexdigest(),
        "first_choice": summary,
        "available": dict(Counter(status.values())),
    }


def main():
    """Check all rows and aggregate counts against the published observation."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("evalplus", "bigcodebench", "ifeval", "aime25", "aime26"):
        parser.add_argument("--" + name, type=Path, required=True)
    groups = population(parser.parse_args())
    expected = json.loads(Path(__file__).with_name("review.json").read_bytes())["discovery"]
    with tempfile.TemporaryDirectory() as temp:
        observed = diagnose(reconstruct(Path(temp).resolve()), groups)
    if expected != observed:
        raise ValueError("Discovery outcomes changed")
    print(json.dumps(observed, indent=2))


if __name__ == "__main__":
    main()
