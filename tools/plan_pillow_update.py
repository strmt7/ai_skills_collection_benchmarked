"""Prepare a review-only Pillow lock patch from a version-specific PyPI release document."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml
from audit_dependency_locks import ROOT, locked_versions
from packaging.specifiers import SpecifierSet
from packaging.utils import parse_sdist_filename, parse_wheel_filename
from packaging.version import Version
from verify_crawl4ai_wheel import runtime_inputs

REPORT = "requirements-reports-lock.txt"
CRAWLER = "toolchains/crawl4ai/requirements.txt"
PRESENTATION = "toolchains/pptx-native/requirements.txt"
OWNERS = {REPORT, CRAWLER, PRESENTATION}
HASH = r"--hash=sha256:[0-9a-f]{64}"
CONTINUATION = " \\\n    "


def matrix(root: Path) -> dict[str, str]:
    """Require the report matrix to cover both the crawler and presentation runtimes."""
    workflow = yaml.safe_load((root / ".github/workflows/offline-validation.yml").read_bytes())
    targets = workflow["jobs"]["report-compatibility"]["strategy"]["matrix"]
    if set(targets["os"]) != {"ubuntu-latest", "windows-latest"}:
        raise ValueError("Review the report platform matrix")
    versions = targets["python-version"]
    result = {"cp" + "".join(version.split(".")[:2]): version for version in versions}
    if len(result) != len(versions) or not {"cp313", "cp314"} <= result.keys():
        raise ValueError("Review the report and presentation interpreter matrix")
    return result


def release_hashes(
    data: dict[str, Any], version: str, targets: dict[str, str], *, wheel_dir: Path | None = None
) -> tuple[list[str], dict[str, str]]:
    """Verify x64 coverage and every distinct target wheel, including multiple Linux baselines."""
    info = data["info"]
    if (
        not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version)
        or str(Version(version)) != version
        or info["name"].lower() != "pillow"
        or info["version"] != version
        or info["yanked"] is not False
    ):
        raise ValueError("Expected the requested stable Pillow release")
    requirement = SpecifierSet(info["requires_python"] or "")
    if any(v not in requirement for v in targets.values()):
        raise ValueError("Release excludes a report interpreter")
    identity = ("pillow", Version(version))
    files: dict[str, str] = {}
    source = False
    variants: dict[str, dict[str, str]] = {}
    for item in data["urls"]:
        name = item["filename"]
        digest = item["digests"]["sha256"]
        if (
            item["yanked"] is not False
            or not re.fullmatch(r"[a-zA-Z0-9_.-]+", name)
            or name in files
            or not re.fullmatch("[0-9a-f]{64}", digest)
        ):
            raise ValueError("Invalid, repeated or withdrawn release file")
        files[name] = digest
        if item["packagetype"] == "sdist":
            if source or parse_sdist_filename(name) != identity:
                raise ValueError("Unexpected source distribution")
            source = True
            continue
        if item["packagetype"] != "bdist_wheel":
            raise ValueError("Unexpected distribution type")
        package, release, _, tags = parse_wheel_filename(name)
        if (package, release) != identity:
            raise ValueError("Distribution identity differs from release")
        for tag in tags:
            abi = tag.interpreter
            if abi not in targets or tag.abi != abi:
                continue
            if tag.platform == "win_amd64":
                platform = "windows"
            elif re.fullmatch(r"manylinux_2_[0-9]+_x86_64", tag.platform):
                platform = "linux"
            else:
                continue
            key = f"{abi}-{platform}"
            requirement = SpecifierSet(item["requires_python"] or "")
            platforms = variants.setdefault(key, {})
            if targets[abi] not in requirement or platforms.setdefault(tag.platform, name) != name:
                raise ValueError(f"Incompatible or ambiguous wheel for {key}")
    missing = {f"{abi}-{os_name}" for abi in targets for os_name in ("windows", "linux")} - variants.keys()
    if not source or len(set(files.values())) != len(files):
        raise ValueError("Expected distinct files and one source distribution")
    if missing:
        raise ValueError(f"Missing release wheels for {sorted(missing)}")
    wheels: dict[str, str] = {}
    for key, platforms in variants.items():
        names = set(platforms.values())
        for name in names:
            # One archive may advertise several compatible glibc versions.
            label = key if len(names) == 1 else f"{key}/{name}"
            wheels[label] = name
    if wheel_dir is not None:
        for name in sorted(set(wheels.values())):
            with (wheel_dir / name).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != files[name]:
                    raise ValueError(f"Wheel digest mismatch for {name}")
    return sorted(files.values()), {key: files[name] for key, name in sorted(wheels.items())}


def replace_pin(text: str, old: str, new: str, hashes: list[str], *, native: bool = False) -> str:
    """Replace exactly one complete unmarked record, preserving every other line."""
    joiner = " " if native else CONTINUATION
    record = f"pillow=={new}" + "".join(joiner + "--hash=sha256:" + h for h in hashes)
    suffix = " " + HASH if native else "(?:" + re.escape(CONTINUATION) + HASH + ")+"
    pattern = rf"^pillow=={re.escape(old)}{suffix}$"
    result, count = re.subn(pattern, lambda _: record, text, flags=re.MULTILINE)
    if count != 1 or len(re.findall(r"(?im)^\s*pillow\b", text)) != 1:
        raise ValueError("Expected a single unmarked Pillow record in the reviewed lock format")
    return result


def plan(
    root: Path,
    metadata: bytes,
    version: str,
    *,
    current_metadata: bytes | None = None,
    wheel_dir: Path | None = None,
) -> tuple[dict[str, Any], bytes]:
    """Derive the candidate lock diff and both runtime digests without changing admission."""
    pins = {k: v for k, v in locked_versions(root).items() if k.startswith("pillow==")}
    if len(pins) != 1 or next(iter(pins.values())).locks != OWNERS:
        raise ValueError("Expected one shared Pillow version in the three reviewed locks")
    old = next(iter(pins)).split("==")[1]
    targets = matrix(root)
    if Version(version) < Version(old):
        raise ValueError("Refusing to downgrade Pillow")
    if version != old and (current_metadata is None or wheel_dir is None):
        raise ValueError("Upgrades require --current-metadata and --wheel-dir")
    hashes, wheels = release_hashes(json.loads(metadata), version, targets, wheel_dir=wheel_dir)
    baseline = metadata if current_metadata is None else current_metadata
    old_hashes, old_wheels = (
        (hashes, wheels) if current_metadata is None else release_hashes(json.loads(baseline), old, targets)
    )
    patch: list[str] = []
    for path in sorted(OWNERS):
        raw = (root / path).read_bytes().decode("utf-8")
        current = raw.replace("\r\n", "\n")
        # Git stores the report lock as CRLF binary text and the two tool locks as LF.
        newline = "\r\n" if "\r\n" in raw else "\n"
        if "\r" in current or current.replace("\n", newline) != raw or not current.endswith("\n"):
            raise ValueError(f"Unexpected line endings in {path}")
        native = path == PRESENTATION
        previous = [old_wheels["cp314-windows"]] if native else old_hashes
        if replace_pin(current, old, old, previous, native=native) != current:
            raise ValueError(f"Current release hashes differ in {path}. Reconcile them before upgrading")
        selected = [wheels["cp314-windows"]] if native else hashes
        candidate = replace_pin(current, old, version, selected, native=native)
        candidate = candidate.replace("\n", newline)
        patch.extend(difflib.unified_diff(raw.splitlines(True), candidate.splitlines(True), "a/" + path, "b/" + path))
    if patch and Version(version) == Version(old):
        raise ValueError("Release metadata disagrees for the same version")
    runtime = {}
    for platform in ("windows", "linux"):
        _, admitted = runtime_inputs(root, linux_x86_64=platform == "linux")
        proposal = replace_pin(admitted.decode(), old, version, hashes)
        runtime[platform] = hashlib.sha256(proposal.encode()).hexdigest()
    return {
        "from": old,
        "to": version,
        "metadata_sha256": hashlib.sha256(metadata).hexdigest(),
        "current_metadata_sha256": hashlib.sha256(baseline).hexdigest(),
        "verified_wheels": len(set(wheels.values())) if wheel_dir is not None else 0,
        "files": len(hashes),
        "wheel_sha256": wheels,
        "proposed_crawler_lock_sha256": runtime,
    }, "".join(patch).encode()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True, help="Local PyPI version JSON")
    parser.add_argument("--current-metadata", type=Path, help="Locked PyPI version JSON, required for upgrades")
    parser.add_argument("--wheel-dir", type=Path, help="Downloaded target wheels, required for upgrades")
    parser.add_argument("--json", action="store_true", help="Print the full review record")
    parser.add_argument("--version", required=True, help="Exact stable release to review")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Require a byte-equivalent replay of current pins")
    mode.add_argument("--patch", type=Path, help="Write an upgrade diff to a new file without applying it")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result, patch = plan(
            ROOT,
            args.metadata.read_bytes(),
            args.version,
            current_metadata=args.current_metadata.read_bytes() if args.current_metadata is not None else None,
            wheel_dir=args.wheel_dir,
        )
        if args.check and patch:
            raise ValueError("Release differs from current locks")
        if args.patch is not None:
            if not patch:
                raise ValueError("No version change to stage")
            with args.patch.open("xb") as stream:
                stream.write(patch)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"ok": True, **result}, indent=2))
    else:
        print("Current pins reproduced" if args.check else "Review patch written. Candidate remains unqualified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
