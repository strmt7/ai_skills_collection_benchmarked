"""Reproduce the separate maintained-library diagnostic without model calls."""

import argparse
import hashlib
import json
import runpy
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVISION = "5f5f897aacc0a0c8945a0801701cde577d114c67"
MANIFEST = "3afc34e318a3c2b45fc52747159b48cecf37047e91a75b61495653e615eca838"


def check(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Different input {path.name}")


def diagnose(study, root, tasks):
    """Check each explanation against the unrestricted winner and its independently counted status."""
    status = study["reasons"](root)
    manifest = json.loads((root / "package-manifest.json").read_bytes())
    categories = {item["id"]: item["category"] for item in manifest["skills"]}
    search = study["lookup"].search
    result = {}
    for group in ("python", "python-transfer", "bigcodebench"):
        counts = Counter()
        for start in range(0, len(tasks[group]), 8):
            batch = tasks[group][start : start + 8]
            options = {"exact": False, "limit": 1, "also": tuple(batch[1:])}
            first = search(root, batch[0], details=True, **options)
            pages = search(root, batch[0], explain=True, can=study["ACTIONS"], recommend=True, **options)
            for original, page in zip(first["pages"], pages["pages"], strict=True):
                key = original["matches"][0]["id"]
                if page["decision"] == "unavailable":
                    reason = page["unavailable_reason"]
                    if page["matches"] or reason != status[key] or reason == "eligible":
                        raise ValueError("Incorrect exclusion")
                    if reason == "undeclared":
                        counts[categories[key]] += 1
                elif "unavailable_reason" in page or status[key] != "eligible":
                    raise ValueError("Unexpected explanation or missed exclusion")
        result[group] = dict(counts)
    return result


def replay(args):
    script = HERE.parent / "installed-task-batches/verify.py"
    check(script, "7577340f83750ae50bf9af6e01bee3ba73fa3da53e64a0601631a6c523e0b3f0")
    check(Path("tools/_installed_search.py"), "befae2dcca3d426d600b20aedaf144490ddeaf0200063b877f012d4314045778")
    check(Path("tools/_package_ranking.py"), "7d34baefae19c2e4b4822eafed2ee803d586ed3d9cad41a1b019130caff524f7")
    study = runpy.run_path(str(script))
    tasks = study["population"](args)
    packages = study["packages"]
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / "library.zip"
        ids, _ = packages._portable_selection(packages._read_manifest(Path.cwd(), REVISION))
        packages._render_layout(
            Path.cwd(), REVISION, ids, archive, linux_cocoindex=False, maintained=True, library=True
        )
        root = Path(temp).resolve() / "installed"
        packages.extract(archive, root)
        check(root / "package-manifest.json", MANIFEST)
        return {"discovery": study["diagnose"](root, tasks), "undeclared_categories": diagnose(study, root, tasks)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("evalplus", "bigcodebench", "ifeval", "aime25", "aime26"):
        parser.add_argument("--" + name, type=Path, required=True)
    observed = replay(parser.parse_args())
    expected = json.loads((HERE / "review.json").read_bytes())
    if any(expected[key] != value for key, value in observed.items()):
        raise ValueError("Maintained-library observations changed")
    print(json.dumps(observed, indent=2))


if __name__ == "__main__":
    main()
