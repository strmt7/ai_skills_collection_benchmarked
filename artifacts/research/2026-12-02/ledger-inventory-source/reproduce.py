"""Exercise the normal ledger CLI against pinned and edited scratch mirrors."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

CASES = (
    "unchanged",
    "normalized-line-endings",
    "edited-helper",
    "edited-entrypoint",
    "missing-helper",
    "added-resource",
    "added-nested-skill",
    "wrong-entrypoint-signature",
    "changed-executable-mode",
)


def observe(root, repo, implementation, condition):
    root.mkdir()
    tools = root / "tools"
    tools.mkdir()
    for name in ("manage_improvement_ledger.py", "build_catalog.py"):
        shutil.copyfile(implementation / name, tools / name)
    mirror = root / "included/skills/fixture"
    mirror.mkdir(parents=True)
    guide = mirror / "SKILL.md"
    helper = mirror / "helper.py"
    guide.write_bytes(b"---\nname: evidence-fixture\ndescription: Review pinned example bytes.\n---\n\n# Fixture\n")
    helper.write_bytes(b"def render():\n    return 'original'\n")
    env = {**os.environ, "PYTHONPATH": str(repo / "tools")}
    fingerprint_code = (
        "from build_catalog import sha256_file, sha256_tree\n"
        "from pathlib import Path\n"
        "import json\n"
        "mirror = Path('included/skills/fixture')\n"
        "print(json.dumps([sha256_tree(mirror), sha256_file(mirror / 'SKILL.md')]))\n"
    )
    fingerprint = subprocess.check_output(
        [sys.executable, "-B", "-c", fingerprint_code],
        cwd=root,
        env={**env, "PYTHONPATH": os.pathsep.join(map(str, (tools, repo / "tools")))},
        timeout=20,
    )
    tree, entrypoint = json.loads(fingerprint)
    entry = {
        "id": "fixture",
        "category": "coding",
        "source_repo": "example/skills",
        "mirrored_path": mirror.relative_to(root).as_posix(),
        "commit_sha": "1" * 40,
        "skill_dir_sha256": tree,
        "skill_file_sha256": entrypoint,
    }
    if condition == "wrong-entrypoint-signature":
        entry["skill_file_sha256"] = "0" * 64
    if condition == "changed-executable-mode":
        entry["file_modes"] = {"SKILL.md": "100644", "helper.py": "100644"}
    catalog = root / "catalog.json"
    catalog.write_text(json.dumps([entry]), encoding="utf-8")
    ledger = root / "ledger.json"
    records = root / "ledger_reviews"
    records.mkdir()
    command = [
        sys.executable,
        "-B",
        str(tools / "manage_improvement_ledger.py"),
        "--ledger",
        str(ledger),
        "--catalog",
        str(catalog),
        "--json",
    ]
    subprocess.run(command, cwd=root, env=env, check=True, capture_output=True, timeout=20)
    baseline = ledger.read_bytes()
    if condition == "normalized-line-endings":
        for path in (guide, helper):
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    elif condition == "edited-helper":
        helper.write_bytes(b"def render():\n    return 'later edit'\n")
    elif condition == "edited-entrypoint":
        guide.write_bytes(guide.read_bytes() + b"\nChanged guidance.\n")
    elif condition == "missing-helper":
        helper.unlink()
    elif condition == "added-resource":
        (mirror / "new-guide.md").write_bytes(b"# Added resource\n")
    elif condition == "added-nested-skill":
        nested = mirror / "nested"
        nested.mkdir()
        (nested / "SKILL.md").write_bytes(b"# Separate skill\n")
    elif condition == "changed-executable-mode":
        helper.chmod(0o755)
    result = subprocess.run(
        [*command, "--inventory-skill", "fixture"], cwd=root, env=env, capture_output=True, timeout=20
    )
    report = json.loads(result.stdout)
    assert not result.stderr
    record = records / "fixture.json"
    inventory = json.loads(record.read_bytes()) if record.is_file() else None
    if inventory:
        assert inventory["source_signature"] == {
            name: entry[name] for name in ("commit_sha", "skill_dir_sha256", "skill_file_sha256")
        }
    return {
        "condition": condition,
        "exit": result.returncode,
        "errors": report["errors"],
        "base_ledger_unchanged": ledger.read_bytes() == baseline,
        "review_written": record.is_file(),
        "resources": sorted(inventory["phases"]["research"]["resources"]) if inventory else [],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    args = parser.parse_args()
    stage = args.stage.resolve()
    stage.mkdir(mode=0o700)
    repo = Path.cwd()
    cases = CASES if os.name == "posix" else CASES[:-1]
    rows = [observe(stage / condition, repo, args.implementation.resolve(), condition) for condition in cases]
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
