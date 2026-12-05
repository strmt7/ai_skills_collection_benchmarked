#!/usr/bin/env python3
"""Verify the collection's source lock and mirrored skills.

Use --source-root or AI_SKILL_SOURCE_ROOT to also check staged upstream
repositories against the recorded commit, tree, origin and skill hashes.
Use --strict with staged repositories to require clean checkouts and known
directory names.
"""

from __future__ import annotations

import argparse
import json
import stat
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build_catalog  # noqa: E402  (sys.path must be extended first)
from _bootstrap_paths import checked_path  # noqa: E402
from _lib_b import dependency_graphs  # noqa: E402
from _lib_b import source_lock as lock_format  # noqa: E402
from _lib_b.io_utils import read_json  # noqa: E402
from _lib_b.source_lock import resolve_source_root  # noqa: E402

DEFAULT_LOCK = ROOT / "data" / "source_lock.json"
_GIT_TIMEOUT_SECONDS = 60


@dataclass
class Report:
    """Accumulate source-lock errors and completed inventory checks."""

    errors: list[str] = field(default_factory=list)
    checked_sources: int = 0
    checked_source_skills: int = 0
    checked_mirror_skills: int = 0

    def fail(self, message: str) -> None:
        """Append one error in validation order.

        Parameters
        ----------
        message : str
            Human-readable validation error.
        """
        self.errors.append(message)

    def ok(self) -> bool:
        """Check whether validation recorded any errors.

        Returns
        -------
        bool
            True when no error has been recorded.
        """
        return not self.errors


def load_json(path: Path) -> Any:
    """Read a validation input and attach its path to decoding errors.

    Parameters
    ----------
    path : Path
        Lock or catalog JSON to load.

    Returns
    -------
    object
        Successfully decoded Python value.

    Raises
    ------
    OSError
        If opening or reading the input fails.
    ValueError
        If the input is not a regular file or decoding fails.
    """
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError(f"{path}: JSON input must be a regular file")
    try:
        return read_json(path)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"{path}: invalid JSON input: {error}") from None


def run_git(path: Path, *args: str) -> str:
    """Read Git output for an upstream checkout.

    Parameters
    ----------
    path : Path
        Staged checkout where Git runs with long path support.
    *args : str
        Git command and options as separate arguments.

    Returns
    -------
    str
        Standard output without surrounding whitespace.

    Raises
    ------
    OSError
        If the Git executable cannot run.
    RuntimeError
        If Git exceeds the command time limit, fails, or writes diagnostics
        to standard error.
    """
    try:
        result = subprocess.run(
            ["git", "-c", "core.longpaths=true", "-C", str(path), *args],
            text=True,
            capture_output=True,
            check=True,
            timeout=_GIT_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"git {' '.join(args)} timed out in {path} after {_GIT_TIMEOUT_SECONDS}s") from None
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        raise RuntimeError(f"git {' '.join(args)} failed in {path}: {stderr}") from None
    if result.stderr.strip():
        raise RuntimeError(f"git {' '.join(args)} reported diagnostics in {path}: {result.stderr.strip()}")
    return result.stdout.strip()


def validate_sources_structure(lock: dict[str, Any], report: Report) -> None:
    """Record incompatible source rows and duplicate lock identities.

    Parameters
    ----------
    lock : dict
        Parsed source lock.
    report : Report
        Report that receives structural errors in lock order.
    """
    sources = lock.get("sources")
    if not isinstance(sources, list):
        return
    seen_dirs: set[str] = set()
    seen_skills: dict[str, str] = {}
    source_fields = ("repo", "origin_url", "local_dir", "commit_sha", "tree_sha")
    skill_fields = ("id", "source_path", "skill_file_sha256", "skill_dir_sha256")
    for row_number, source in enumerate(sources, 1):
        if not isinstance(source, dict):
            report.fail(f"source row {row_number} must be an object")
            continue
        repo = source.get("repo", f"source row {row_number}")
        for field_name in source_fields:
            value = source.get(field_name)
            if not isinstance(value, str) or (field_name == "repo" and not value.strip()):
                report.fail(f"{repo}: missing field {field_name!r} or invalid text")
        for field_name in ("commit_sha", "tree_sha"):
            value = source.get(field_name)
            if isinstance(value, str) and lock_format.GIT_OBJECT_ID.fullmatch(value) is None:
                report.fail(f"{repo}: {field_name} must be a lowercase 40-character Git object ID")
        directory = source.get("local_dir")
        if not lock_format.is_checkout_name(directory):
            report.fail(f"{repo}: local_dir must be a portable checkout directory name")
        elif directory.casefold() in seen_dirs:
            report.fail(f"{repo}: duplicate checkout directory {directory!r}")
        else:
            seen_dirs.add(directory.casefold())
        if lock.get("lock_version") == lock_format.LOCK_VERSION:
            origin = source.get("origin_url")
            normalized = lock_format.normalize_origin(origin)
            if normalized is None or normalized != origin:
                report.fail(f"{repo}: origin_url must be a canonical public GitHub URL")
        skills = source.get("skills")
        if not isinstance(skills, list):
            report.fail(f"{repo}: skills must be a list")
            continue
        if type(source.get("skill_count")) is not int or source["skill_count"] != len(skills):
            report.fail(f"{repo}: skill_count != len(skills)")
        for skill in skills:
            if not isinstance(skill, dict):
                report.fail(f"{repo}: skill entry must be an object")
                continue
            sid = skill.get("id")
            if isinstance(sid, str):
                if sid in seen_skills:
                    report.fail(f"duplicate skill id {sid!r}: appears in {seen_skills[sid]} and {repo}")
                else:
                    seen_skills[sid] = str(repo)
            try:
                build_catalog.validate_credential_policy(skill.get("credential_policy_version", 1))
            except ValueError as exc:
                report.fail(f"{repo}, skill {sid!r}: {exc}")
            for field_name in skill_fields:
                value = skill.get(field_name)
                if not isinstance(value, str) or (field_name in {"id", "source_path"} and not value.strip()):
                    report.fail(f"{repo}, skill {sid!r}: missing field {field_name!r} or invalid text")
            for field_name in ("skill_file_sha256", "skill_dir_sha256"):
                value = skill.get(field_name)
                if isinstance(value, str) and lock_format.SKILL_SHA256.fullmatch(value) is None:
                    report.fail(f"{repo}, skill {sid!r}: {field_name} must be a lowercase 64-character SHA-256 digest")


def validate_mirrors(lock: dict[str, Any], report: Report) -> None:
    """Verify local mirror hashes for every locked skill with a catalog.

    Parameters
    ----------
    lock : dict
        Source lock whose structure has already passed validation.
    report : Report
        Report that receives mirror counts and validation errors.

    Notes
    -----
    A standalone lock can be checked structurally without a local catalog.
    """
    try:
        catalog_path = checked_path(ROOT, "data/skills_catalog.json")
        if not catalog_path.exists():
            return
        entries = load_json(catalog_path)
    except (OSError, ValueError) as error:
        report.fail(str(error))
        return
    if not isinstance(entries, list):
        report.fail("catalog must be an array of skill entries")
        return
    catalog: dict[str, dict[str, Any]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            report.fail("catalog entries must have a text skill id")
            return
        sid = entry["id"]
        if sid in catalog:
            report.fail(f"duplicate catalog skill id {sid!r}")
            return
        catalog[sid] = entry

    for source in lock.get("sources", []):
        for skill in source.get("skills", []):
            sid = skill["id"]
            entry = catalog.get(sid)
            if entry is None:
                report.fail(f"{sid}: missing catalog entry for locked skill")
                continue
            mirror_path = entry.get("mirrored_path")
            if not isinstance(mirror_path, str) or not mirror_path:
                report.fail(f"{sid}: catalog entry must declare a mirror path")
                continue
            try:
                skill_md = checked_path(ROOT, f"{mirror_path}/SKILL.md")
                mirror = skill_md.parent
            except (OSError, ValueError) as error:
                report.fail(f"{sid}: invalid mirror path: {error}")
                continue
            if not mirror.is_dir():
                report.fail(f"{sid}: mirrored path missing: {mirror}")
                continue
            if not skill_md.is_file():
                report.fail(f"{sid}: mirror SKILL.md missing at {skill_md}")
                continue
            policy = skill.get("credential_policy_version", 1)
            if entry.get("credential_policy_version", 1) != policy:
                report.fail(f"{sid}: catalog and source lock credential policies differ")
            try:
                actual_file = build_catalog.sha256_file(skill_md, credential_policy=policy)
                if actual_file != skill["skill_file_sha256"]:
                    report.fail(
                        f"{sid}: mirror SKILL.md hash mismatch (expected {skill['skill_file_sha256']}, got {actual_file})"
                    )
                if skill.get("file_modes") != entry.get("file_modes"):
                    report.fail(f"{sid}: catalog and source lock file modes differ")
                actual_tree = build_catalog.sha256_tree(
                    mirror, file_modes=skill.get("file_modes"), credential_policy=policy
                )
            except (OSError, ValueError) as exc:
                report.fail(f"{sid}: mirrored resource/mode validation failed: {exc}")
                continue
            if actual_tree != skill["skill_dir_sha256"]:
                report.fail(
                    f"{sid}: mirror directory hash mismatch (expected {skill['skill_dir_sha256']}, got {actual_tree})"
                )
            report.checked_mirror_skills += 1


def validate_live_checkouts(
    lock: dict[str, Any],
    source_root: Path,
    *,
    strict: bool,
    report: Report,
) -> None:
    """Check staged upstream identities and skill hashes.

    Parameters
    ----------
    lock : dict
        Source lock whose structure has already passed validation.
    source_root : Path
        Directory containing the staged upstream Git roots.
    strict : bool
        Require clean checkouts and reject unknown staged directories.
    report : Report
        Report that receives live repository and skill counts and errors.
    """
    if not source_root.is_dir():
        report.fail(f"--source-root does not exist: {source_root}")
        return

    declared_dirs = {source["local_dir"] for source in lock.get("sources", [])}
    allowed_unused = set(lock.get("unused_staged_source_dirs", []))

    if strict:
        try:
            staged_dirs = {path.name for path in source_root.iterdir() if path.is_dir()}
        except OSError as error:
            report.fail(f"unable to list staged source directories: {error}")
            return
        unexpected = staged_dirs - declared_dirs - allowed_unused
        if unexpected:
            report.fail(f"unexpected source directories: {sorted(unexpected)}")

    for source in lock.get("sources", []):
        repo_dir = source_root / source["local_dir"]
        if not repo_dir.is_dir():
            report.fail(f"missing source checkout: {source['local_dir']}")
            continue
        try:
            lock_format.require_checkout_root(repo_dir, run_git(repo_dir, "rev-parse", "--show-toplevel"))
            if run_git(repo_dir, "rev-parse", "HEAD") != source["commit_sha"]:
                report.fail(f"{source['repo']}: commit mismatch")
            if run_git(repo_dir, "rev-parse", "HEAD^{tree}") != source["tree_sha"]:
                report.fail(f"{source['repo']}: tree mismatch")
            observed_origin = run_git(repo_dir, "config", "--get", "remote.origin.url")
            if lock["lock_version"] == lock_format.LOCK_VERSION:
                normalized = lock_format.normalize_origin(observed_origin)
                origin_matches = normalized is not None and normalized.casefold() == source["origin_url"].casefold()
            else:
                origin_matches = observed_origin == source["origin_url"]
            if not origin_matches:
                report.fail(f"{source['repo']}: origin mismatch")
            if strict and run_git(repo_dir, "status", "--short"):
                report.fail(f"{source['repo']}: source checkout is dirty")
        except (OSError, RuntimeError, ValueError) as exc:
            report.fail(str(exc))
            continue

        report.checked_sources += 1
        for skill in source["skills"]:
            try:
                skill_file = checked_path(repo_dir, skill["source_path"])
            except (OSError, ValueError) as error:
                report.fail(f"{skill['id']}: invalid upstream skill path: {error}")
                continue
            if not skill_file.is_file():
                report.fail(f"{skill['id']}: missing SKILL.md at source path {skill['source_path']}")
                continue
            skill_dir = skill_file.parent
            policy = skill.get("credential_policy_version", 1)
            try:
                if build_catalog.sha256_file(skill_file, credential_policy=policy) != skill["skill_file_sha256"]:
                    report.fail(f"{skill['id']}: upstream SKILL.md hash mismatch")
                if (
                    build_catalog.sha256_tree(
                        skill_dir,
                        file_modes=skill.get("file_modes"),
                        credential_policy=policy,
                        replacements=dependency_graphs.for_entry(
                            {**skill, "source_repo": source["repo"], "commit_sha": source["commit_sha"]},
                            skill_dir,
                            root=ROOT,
                        ),
                    )
                    != skill["skill_dir_sha256"]
                ):
                    report.fail(f"{skill['id']}: upstream directory hash mismatch")
            except (OSError, ValueError) as exc:
                report.fail(f"{skill['id']}: upstream resource/mode validation failed: {exc}")
            report.checked_source_skills += 1


def build_parser() -> argparse.ArgumentParser:
    """Declare the offline mirror and local source checkout checks.

    Returns
    -------
    ArgumentParser
        Parser for the lock file, optional upstream checkout root, strict
        worktree checks, and output format.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Validate data/source_lock.json structurally and (optionally) "
            "against local upstream checkouts. Runs with no arguments in "
            "offline mode (structural + mirror hash checks)."
        ),
    )
    parser.add_argument(
        "--source-root",
        default=None,
        help=(
            "Directory containing local upstream checkouts. If omitted, the "
            f"{lock_format.ENV_SOURCE_ROOT} environment variable is consulted. "
            "If it is unset or empty, only offline checks run."
        ),
    )
    parser.add_argument(
        "--lock",
        default=str(DEFAULT_LOCK),
        help="Path to source_lock.json (default: data/source_lock.json in the repo root).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on dirty upstream worktrees and unexpected staged source dirs (live mode only).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit a machine-readable JSON summary instead of human-readable text.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run source-lock validation and print one result.

    Parameters
    ----------
    argv : list of str or None
        Command arguments excluding the script name. None reads the process
        argument list.

    Returns
    -------
    int
        Zero when the requested validation passes. One for reported input or
        validation errors. The parser handles invalid command-line syntax.
    """
    args = build_parser().parse_args(argv)
    report = Report()
    lock = None

    try:
        lock = load_json(Path(args.lock))
    except (OSError, ValueError) as error:
        report.fail(str(error))
    else:
        if not isinstance(lock, dict):
            report.fail("source lock must be an object")
        else:
            report.errors.extend(lock_format.metadata_errors(lock))
            validate_sources_structure(lock, report)

    source_root = None
    try:
        source_root = resolve_source_root(args.source_root)
    except (OSError, ValueError) as error:
        report.fail(str(error))
    mode = "live" if source_root else "offline"

    if isinstance(lock, dict) and report.ok():
        for source in lock["sources"]:
            try:
                build_catalog.validate_preserved_notice(ROOT, source.get("preserved_notice"), source["commit_sha"])
            except (OSError, ValueError) as error:
                report.fail(f"{source['repo']}: {error}")
        validate_mirrors(lock, report)
        if source_root:
            validate_live_checkouts(lock, source_root, strict=args.strict, report=report)

    if args.json:
        print(
            json.dumps(
                {
                    "mode": mode,
                    "ok": report.ok(),
                    "errors": report.errors,
                    "checked_sources": report.checked_sources,
                    "checked_source_skills": report.checked_source_skills,
                    "checked_mirror_skills": report.checked_mirror_skills,
                    "source_root": str(source_root) if source_root else None,
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        if report.ok():
            parts = [f"mode={mode}"]
            if report.checked_sources:
                parts.append(f"sources={report.checked_sources}")
            if report.checked_source_skills:
                parts.append(f"upstream_skills={report.checked_source_skills}")
            if report.checked_mirror_skills:
                parts.append(f"mirror_skills={report.checked_mirror_skills}")
            print(f"OK: source_lock valid ({', '.join(parts)})")
        else:
            for message in report.errors:
                print(f"FAIL: {message}", file=sys.stderr)
    return 0 if report.ok() else 1


if __name__ == "__main__":
    raise SystemExit(main())
