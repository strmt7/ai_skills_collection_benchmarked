"""Replay baseline archives and run maintained packages from a relocated installation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[4]
BASE = "b3d3f9d1aed9c2e00d4cfb105442ab0259948eb1"
RESEARCH = ROOT / "artifacts/research/2026-12-02"
MAKE = "akin-ozer-cc-devops-skills-devops-skills-plugin-skills-makefile-generator-skill-md"
COSMOS = "microsoft-skills-github-plugins-azure-sdk-python-skills-azure-cosmos-py-skill-md"
HISTORICAL = "affaan-m-everything-claude-code-agents-skills-coding-standards-skill-md"
SELECTED = (MAKE, COSMOS, HISTORICAL)

sys.path.insert(0, str(ROOT / "tools"))
import package_skills
from validate_improved_skills import package_inventory


def cli(*args: str | Path) -> dict:
    command = [sys.executable, "-B", ROOT / "tools/package_skills.py", *args]
    return json.loads(subprocess.check_output(command, cwd=ROOT, timeout=60))


def archive_compatibility(scratch: Path) -> list:
    recorded = json.loads((RESEARCH / "detached-package-boundaries/controls.json").read_bytes())
    verified = []
    for known in recorded["relocated_historic_zip_replay"]:
        output = scratch / "baseline.zip"
        report = known["report"]
        package_skills.assemble(
            ROOT,
            report["collection_commit"],
            [known["locked_skill"]],
            output,
            linux_cocoindex=known["linux_cpuprovider"],
        )
        assert cli("verify", output) == report
        assert output.stat().st_size == known["archive_bytes"]
        verified.append({"bytes": output.stat().st_size, **report})
        output.unlink()
    return verified


def links_in_installation(installation: Path, manifest: dict) -> int:
    walker = runpy.run_path(str(RESEARCH / "detached-package-boundaries/reproduce.py"))["walk"]
    roots = {item["maintained_entrypoint"].removesuffix("/SKILL.md") for item in manifest["skills"]}
    names = {item["entrypoint"] for item in manifest["skills"]}
    names.update(
        name
        for name in manifest["files"]
        if name.endswith(".md") and any(name.startswith(root + "/") for root in roots) and "/provenance/" not in name
    )
    count = 0
    for name in sorted(names):
        markdown = (installation / name).read_bytes()
        document = subprocess.check_output(["pandoc", "-f", "commonmark", "-t", "json"], input=markdown, timeout=15)
        for node in walker(json.loads(document)["blocks"]):
            if node.get("t") != "Link":
                continue
            target = urlsplit(node["c"][2][0])
            if target.scheme or target.netloc or not target.path:
                continue
            path = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(target.path)))
            assert (installation / path).exists(), (name, path)
            count += 1
    return count


def native_execution(installation: Path, args: argparse.Namespace) -> dict:
    makefile = installation / "included/improved/skills/makefile-generator-cpp"
    make = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", makefile, "-p", "test_generator.py"],
        cwd=installation,
        env={**os.environ, "TASK_REQUIRE_CPP": "1"},
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    assert "Ran 6 tests" in make.stderr and "skipped" not in make.stderr
    cosmos = RESEARCH / "azure-cosmos-container-review"
    sdk = subprocess.check_output(
        [
            args.sdk_python,
            "-B",
            "-c",
            """
import json, runpy, sys
from pathlib import Path
control = runpy.run_path(sys.argv[1])
control["admit_sdk"](Path(sys.argv[2]), Path(sys.argv[3]))
reproduce = control["reproduce"]
reproduce.__globals__["SCRIPT"] = Path(sys.argv[4])
print(json.dumps(reproduce()))
""",
            cosmos / "reproduce.py",
            args.cosmos_wheel,
            args.core_wheel,
            installation / "included/improved/skills/azure-cosmos-container/scripts/setup_cosmos_container.py",
        ],
        cwd=installation,
        timeout=60,
    )
    actual = json.loads(sdk)
    expected = json.loads((cosmos / "controls.json").read_bytes())["released_sdk_transport_control"]
    assert actual == expected
    return {
        "make": subprocess.check_output(["make", "--version"], text=True, timeout=10).splitlines()[0],
        "cxx": subprocess.check_output(["g++", "--version"], text=True, timeout=10).splitlines()[0],
        "makefile_cases": 6,
        "cosmos_sdk_cases": actual["native_cases"],
        "cosmos_request_count": len(actual["http_receipts"]),
    }


def maintained_archive(scratch: Path, collection: str, args: argparse.Namespace) -> dict:
    first, second = scratch / "first.zip", scratch / "reordered.zip"
    option = [argument for skill in SELECTED for argument in ("--skill", skill)]
    head = package_skills.git_bytes(ROOT, "rev-parse", "HEAD").decode().strip()
    if collection == head:
        report = cli("export", "--maintained", "--linux-cocoindex", *option, "--output", first)
    else:
        package_skills.assemble(ROOT, collection, list(SELECTED), first, linux_cocoindex=True, maintained=True)
        report = package_skills.verify(first)
    package_skills.assemble(ROOT, collection, list(reversed(SELECTED)), second, linux_cocoindex=True, maintained=True)
    assert first.read_bytes() == second.read_bytes()
    second.unlink()
    assert cli("verify", first) == report
    installation = scratch / "Installed workspace é"
    assert cli("extract", first, "--destination", installation) == report
    manifest = json.loads((installation / package_skills.MANIFEST).read_bytes())
    assert manifest["schema_version"] == 2 and manifest["variant"] == "maintained"
    assert {item["id"] for item in manifest["skills"]} == set(SELECTED)
    historical_pin = "846ffb75da9a5f4e677d927af1ad4a1951652267"
    verified = {}
    for item in manifest["skills"]:
        identifier = item["id"]
        prefix = item["maintained_entrypoint"].removesuffix("/SKILL.md")
        for route in ("source_entrypoint", "source_notice"):
            assert (installation / item[route]).is_file()
        assert item["performance_status"] == "unbenchmarked"
        if identifier == HISTORICAL:
            assert item["commit_sha"] == historical_pin
        members = {name: row for name, row in manifest["files"].items() if name.startswith(prefix + "/")}
        if collection == head:
            inventory = package_inventory(ROOT / package_skills.OVERLAY_MANIFEST, identifier, ROOT)
            expected = {
                f"{prefix}/{name}": (row["raw_sha256"], row["git_blob"], row["git_mode"])
                for name, row in inventory["files"].items()
            }
        else:
            expected = {
                name: (hashlib.sha256(data).hexdigest(), oid, mode)
                for name, mode, oid, data in package_skills.snapshot(ROOT, collection, prefix)
            }
        assert expected == {name: (row["sha256"], row["git_blob"], row["mode"]) for name, row in members.items()}
        verified[identifier] = {
            "files": len(members),
            "source_commit": item["commit_sha"],
            "original_sha256": members[item["source_entrypoint"]]["sha256"],
            "license_sha256": members[item["source_notice"]]["sha256"],
        }
    return {
        "archive": report,
        "archive_bytes": first.stat().st_size,
        "reordered_archive_bytes_match": True,
        "local_links_verified": links_in_installation(installation, manifest),
        "maintained_packages": verified,
        "relocated_native_controls": native_execution(installation, args),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default=BASE)
    parser.add_argument("--sdk-python", type=Path, required=True)
    parser.add_argument("--cosmos-wheel", type=Path, required=True)
    parser.add_argument("--core-wheel", type=Path, required=True)
    args = parser.parse_args()
    args.cosmos_wheel, args.core_wheel = args.cosmos_wheel.resolve(), args.core_wheel.resolve()
    revision = package_skills.git_bytes(ROOT, "rev-parse", "--verify", f"{args.revision}^{{commit}}").decode().strip()
    with tempfile.TemporaryDirectory(prefix="maintained-delivery-") as directory:
        scratch = Path(directory)
        result = {
            "baseline_archives": archive_compatibility(scratch),
            "maintained": maintained_archive(scratch, revision, args),
        }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
