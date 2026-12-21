#!/usr/bin/env python3
"""Compare a locked skill selection against two verified upstream Git trees."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from bisect import bisect_left
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

from _lib_b.source_lock import metadata_errors

MAX_INPUT_BYTES = 64 * 1024 * 1024
MODES = {"tree": {"040000"}, "blob": {"100644", "100755", "120000"}, "commit": {"160000"}}
OBJECT_ID = re.compile(r"[0-9a-f]{40}\Z")


def read_object(path: Path) -> tuple[dict[str, Any], str]:
    """Read a bounded native JSON capture and hash its uncompressed bytes.

    Parameters
    ----------
    path : Path
        Plain JSON or gzip-compressed capture path.

    Returns
    -------
    tuple[dict[str, Any], str]
        Decoded object and SHA-256 digest of its uncompressed bytes.

    Raises
    ------
    ValueError
        If the input exceeds its budget or contains ambiguous JSON.
    OSError
        If the capture cannot be read.
    """
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the byte limit: {path}")
    if path.suffix == ".gz":
        with gzip.open(path, "rb") as stream:
            raw = stream.read(MAX_INPUT_BYTES + 1)
    else:
        raw = path.read_bytes()
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the byte limit: {path}")

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject(value: str) -> None:
        raise ValueError(f"Nonfinite JSON number: {value}")

    value = json.loads(raw, object_pairs_hook=unique, parse_constant=reject)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value, hashlib.sha256(raw).hexdigest()


def git_id(value: Any) -> str:
    """Validate an immutable Git SHA-1 object identifier.

    Parameters
    ----------
    value : Any
        Unvalidated object ID from a capture.

    Returns
    -------
    str
        Canonical lowercase 40-character object ID.

    Raises
    ------
    ValueError
        If the value is not a supported object identity.
    """
    if not isinstance(value, str) or not OBJECT_ID.fullmatch(value):
        raise ValueError("Expected a lowercase 40-character Git object ID")
    return value


def git_path(value: Any) -> str:
    """Validate a canonical POSIX-style Git tree path.

    Parameters
    ----------
    value : Any
        Unvalidated path from a tree or lock.

    Returns
    -------
    str
        Original canonical relative path.

    Raises
    ------
    ValueError
        If the tree path is invalid.
    """
    if not isinstance(value, str) or not value or "\0" in value or "\\" in value:
        raise ValueError("Invalid Git tree path")
    path = PurePosixPath(value)
    if (
        not path.parts
        or path.is_absolute()
        or path.as_posix() != value
        or any(part in {".", ".."} for part in path.parts)
    ):
        raise ValueError("Noncanonical Git tree path")
    return value


def verify_tree(
    tree: dict[str, Any], expected_root: str, *, commit_sha: str | None = None
) -> dict[str, dict[str, str]]:
    """Reconstruct every tree object and verify its recorded identity.

    Parameters
    ----------
    tree : dict[str, Any]
        Complete, nontruncated recursive tree capture.
    expected_root : str
        Recorded Git object identity of the root.
    commit_sha : str or None, default=None
        A request made by commit can echo its SHA. Always reconstruct the declared root.

    Returns
    -------
    dict[str, dict[str, str]]
        Flat inventory of verified entries keyed by canonical paths.

    Raises
    ------
    ValueError
        If the capture, entry or reconstructed tree identity differs.
    """
    expected_root = git_id(expected_root)
    allowed = {expected_root}
    if commit_sha is not None:
        allowed.add(git_id(commit_sha))
    if (
        git_id(tree.get("sha")) not in allowed
        or tree.get("truncated") is not False
        or not isinstance(tree.get("tree"), list)
    ):
        raise ValueError("Git tree is truncated, malformed, or bound to a different root")
    entries: dict[str, dict[str, str]] = {}
    children: dict[str, list[dict[str, str]]] = {"": []}
    for raw in tree["tree"]:
        if not isinstance(raw, dict):
            raise ValueError("Git tree entry must be an object")
        path, kind, mode, sha = git_path(raw.get("path")), raw.get("type"), raw.get("mode"), git_id(raw.get("sha"))
        if not isinstance(kind, str) or not isinstance(mode, str) or kind not in MODES or mode not in MODES[kind]:
            raise ValueError(f"Unsupported Git object type or mode: {path}")
        if path in entries:
            raise ValueError(f"Duplicate Git tree path: {path}")
        entry = {"path": path, "type": kind, "mode": mode, "sha": sha}
        entries[path] = entry
        if kind == "tree":
            children[path] = []
    for path, entry in entries.items():
        parent = str(PurePosixPath(path).parent)
        parent = "" if parent == "." else parent
        if parent not in children:
            raise ValueError(f"Git tree is missing an ancestor: {path}")
        children[parent].append(entry)
    for directory in sorted(children, key=lambda value: value.count("/") + bool(value), reverse=True):

        def sort_key(entry: dict[str, str]) -> bytes:
            name = PurePosixPath(entry["path"]).name.encode("utf-8")
            return name + (b"/" if entry["type"] == "tree" else b"")

        parts = []
        for entry in sorted(children[directory], key=sort_key):
            name = PurePosixPath(entry["path"]).name.encode("utf-8")
            mode = format(int(entry["mode"], 8), "o").encode("ascii")
            parts.append(mode + b" " + name + b"\0" + bytes.fromhex(entry["sha"]))
        payload = b"".join(parts)
        digest = hashlib.sha1(b"tree " + str(len(payload)).encode("ascii") + b"\0" + payload).hexdigest()
        expected = expected_root if not directory else entries[directory]["sha"]
        if digest != expected:
            raise ValueError(f"Git tree object does not match its identity: {directory or '/'}")
    return entries


def commit_tree(commit: dict[str, Any]) -> tuple[str, str]:
    """Read the declared commit and root tree identities.

    Parameters
    ----------
    commit : dict[str, Any]
        Captured commit response.

    Returns
    -------
    tuple[str, str]
        Canonical commit and associated tree object IDs.

    Raises
    ------
    ValueError
        If the response lacks either supported identity.
    """
    tree = commit.get("tree")
    if not isinstance(tree, dict):
        raise ValueError("Git commit response has no tree")
    return git_id(commit.get("sha")), git_id(tree.get("sha"))


def _matching_paths(ordered_paths: list[str], prefix: str) -> Iterator[str]:
    """Yield only the contiguous sorted path range for a prefix."""
    for index in range(bisect_left(ordered_paths, prefix), len(ordered_paths)):
        name = ordered_paths[index]
        if not name.startswith(prefix):
            break
        yield name


def resources(
    entries: dict[str, dict[str, str]], prefix: str, *, ordered_paths: list[str] | None = None
) -> dict[str, dict[str, str]]:
    """Select raw resource entries beneath a directory prefix.

    Parameters
    ----------
    entries : dict[str, dict[str, str]]
        Verified recursive tree inventory keyed by path.
    prefix : str
        Directory prefix including a trailing slash, or empty for the root.
    ordered_paths : list[str] or None, default=None
        Optional sorted inventory path index reused across many selections.
        Without it, preserve the original input iteration order.

    Returns
    -------
    dict[str, dict[str, str]]
        Non-tree resources keyed by names relative to the prefix, with their
        object types, modes and identities.
    """
    if ordered_paths is None:
        selected = ((name, row) for name, row in entries.items() if name.startswith(prefix))
    else:
        selected = ((name, entries[name]) for name in _matching_paths(ordered_paths, prefix))
    return {
        name[len(prefix) :]: {key: row[key] for key in ("type", "mode", "sha")}
        for name, row in selected
        if row["type"] != "tree"
    }


def _unique_entrypoints(entries: dict[str, dict[str, str]]) -> dict[str, str]:
    """Index unambiguous skill folder names across the whole tree, including unselected skills."""
    unique: dict[str, str] = {}
    repeated: set[str] = set()
    for path in entries:
        if path.endswith("/SKILL.md"):
            name = path.split("/")[-2]
            if name in unique:
                repeated.add(name)
            else:
                unique[name] = path
    for name in repeated:
        del unique[name]
    return unique


def _regular_entrypoint(entries: dict[str, dict[str, str]], path: str) -> bool:
    entry = entries.get(path)
    return entry is not None and entry["type"] == "blob" and entry["mode"] in {"100644", "100755"}


def _candidate_moves(old: dict[str, dict[str, str]], new: dict[str, dict[str, str]]) -> dict[str, str]:
    """Pair disappeared directories with newly added directories for comparison only."""
    destinations = _unique_entrypoints(new)
    moves = {}
    for name, source in _unique_entrypoints(old).items():
        target = destinations.get(name)
        if (
            target is not None
            and source.rpartition("/")[0] not in new
            and target.rpartition("/")[0] not in old
            and _regular_entrypoint(old, source)
            and _regular_entrypoint(new, target)
        ):
            moves[source] = target
    return moves


def compare(
    lock: dict[str, Any],
    repo: str,
    old_commit: dict[str, Any],
    old_tree: dict[str, Any],
    new_commit: dict[str, Any],
    new_tree: dict[str, Any],
    input_sha256: dict[str, str],
    *,
    relocation: tuple[str, str] | None = None,
    match_moves: bool = False,
    release: dict[str, Any] | None = None,
    tag: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare a locked skill selection using the supplied Git captures.

    Parameters
    ----------
    lock : dict[str, Any]
        Supported source-lock envelope containing the selected repository.
    repo : str
        Exact owner/repository identity.
    old_commit, old_tree : dict[str, Any]
        Locked commit and its complete recursive tree capture.
    new_commit, new_tree : dict[str, Any]
        Candidate commit and its complete recursive tree capture.
    input_sha256 : dict[str, str]
        Exact digests of the supplied native capture bytes.
    relocation : tuple[str, str] or None, default=None
        Optional explicit mapping between old and new directory prefixes.
    match_moves : bool, default=False
        Compare unique, same-named folders at new locations when the original folder disappeared.
    release, tag : dict[str, Any] or None, default=None
        Optional paired upstream release and tag metadata.

    Returns
    -------
    dict[str, Any]
        Deterministic resource deltas, counts, capture identities and explicit
        limitations. These are not improvement or agent performance scores.

    Raises
    ------
    ValueError
        If the lock, recorded tree identity, captures or mapping differ.
    """
    if (
        not isinstance(repo, str)
        or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
        or any(part in {".", ".."} for part in repo.split("/"))
    ):
        raise ValueError("Expected an owner/repository identity")
    errors = metadata_errors(lock)
    if errors:
        raise ValueError(f"Unsupported source lock: {'; '.join(errors)}")
    sources = lock["sources"]
    selected = [source for source in sources if isinstance(source, dict) and source.get("repo") == repo]
    old_id, old_root = commit_tree(old_commit)
    matching = [source for source in selected if source.get("commit_sha") == old_id]
    if selected and not matching:
        raise ValueError("Old commit does not match the selected source lock")
    if len(matching) != 1:
        raise ValueError("Expected exactly one locked source for the selected repository")
    source = matching[0]
    new_id, new_root = commit_tree(new_commit)
    release_evidence = None
    if release is not None or tag is not None:
        if not isinstance(release, dict) or not isinstance(tag, dict):
            raise ValueError("release and tag evidence must be supplied together")
        name, published, target = release.get("tag_name"), release.get("published_at"), tag.get("object")
        if (
            not isinstance(name, str)
            or not name
            or any(character in name for character in "\r\n\0")
            or not isinstance(published, str)
            or not published
            or release.get("draft") is not False
            or release.get("prerelease") is not False
            or tag.get("ref") != "refs/tags/" + name
            or not isinstance(target, dict)
            or target.get("type") != "commit"
            or target.get("sha") != new_id
        ):
            raise ValueError("stable release tag does not identify the candidate commit")
        try:
            timestamp = datetime.fromisoformat(published)
        except ValueError as exc:
            raise ValueError("release publication timestamp is invalid") from exc
        if timestamp.utcoffset() is None:
            raise ValueError("release publication timestamp must include a timezone")
        release_evidence = {"tag_name": name, "published_at": published}
    if "tree_sha" in source and source["tree_sha"] != old_root:
        raise ValueError("Old tree does not match the selected source lock")
    if relocation is not None and match_moves:
        raise ValueError("Choose either explicit relocation or matching moved folders")
    old = verify_tree(old_tree, old_root, commit_sha=old_id)
    new = verify_tree(new_tree, new_root, commit_sha=new_id)
    moves = _candidate_moves(old, new) if match_moves else {}
    if relocation is not None:
        if not isinstance(relocation, tuple) or len(relocation) != 2:
            raise ValueError("invalid relocation mapping")
        old_prefix, new_prefix = (git_path(prefix) for prefix in relocation)
        if (
            old_prefix == new_prefix
            or old.get(old_prefix, {}).get("type") != "tree"
            or new.get(new_prefix, {}).get("type") != "tree"
        ):
            raise ValueError("relocation requires distinct existing source tree prefixes")
    skills = source.get("skills")
    if (
        not isinstance(skills, list)
        or not skills
        or type(source.get("skill_count")) is not int
        or source["skill_count"] != len(skills)
    ):
        raise ValueError("Source lock skill inventory is inconsistent")
    old_paths, new_paths = (sorted(old), sorted(new)) if len(skills) > 1 else (None, None)
    records: list[dict[str, Any]] = []
    seen_ids, seen_paths = set(), set()
    for skill in skills:
        if not isinstance(skill, dict) or not isinstance(skill.get("id"), str) or not skill["id"]:
            raise ValueError("Malformed locked skill")
        skill_id, path = skill["id"], git_path(skill.get("source_path"))
        if PurePosixPath(path).name != "SKILL.md" or skill_id in seen_ids or path in seen_paths:
            raise ValueError("Locked skill identities and entrypoints must be unique")
        seen_ids.add(skill_id)
        seen_paths.add(path)
        if relocation is not None:
            if not path.startswith(old_prefix + "/"):
                raise ValueError("relocation must cover every locked entrypoint")
            target_path = git_path(new_prefix + path[len(old_prefix) :])
        else:
            target_path = moves.get(path, path)
        if not _regular_entrypoint(old, path):
            raise ValueError(f"Locked entrypoint is absent from its source tree: {path}")
        parent = PurePosixPath(path).parent
        prefix = "" if parent == PurePosixPath(".") else str(parent) + "/"
        target_parent = PurePosixPath(target_path).parent
        target_prefix = "" if target_parent == PurePosixPath(".") else str(target_parent) + "/"

        before = resources(old, prefix, ordered_paths=old_paths)
        after = resources(new, target_prefix, ordered_paths=new_paths)
        names = sorted(before.keys() | after.keys())
        changes = [
            {"path": name, "before": before.get(name), "after": after.get(name)}
            for name in names
            if before.get(name) != after.get(name)
        ]
        records.append(
            {
                "skill_id": skill_id,
                "source_path": path,
                "old_resource_count": len(before),
                "new_resource_count": len(after),
                "new_entrypoint_present": _regular_entrypoint(new, target_path),
                "changed": bool(changes),
                "changes": changes,
                **({"target_source_path": target_path} if relocation is not None or match_moves else {}),
            }
        )
    records.sort(key=lambda item: item["skill_id"])
    report = {
        "schema_version": 1,
        "measurement_kind": "raw_upstream_git_tree_comparison",
        "repository": repo,
        "old_commit": old_id,
        "old_tree": old_root,
        "new_commit": new_id,
        "new_tree": new_root,
        "input_sha256": input_sha256,
        "skill_count": len(records),
        "changed_skills": sum(record["changed"] for record in records),
        "missing_new_entrypoints": sum(not record["new_entrypoint_present"] for record in records),
        "limitations": [
            "Commit-to-tree bindings rely on authentic supplied GitHub API responses; commit signatures are not verified.",
            "Only SHA-1 Git object IDs are supported; matching object IDs do not rule out hash collisions.",
            "Raw directory entries can include nested skills, symlinks or submodules; this is not mirror admission or a runtime audit.",
            "A changed Git object is not proof of an improvement, regression, security fix, or agent performance.",
        ],
        "skills": records,
    }
    if relocation is not None:
        report["relocation"] = {"old_prefix": old_prefix, "new_prefix": new_prefix}
        report["limitations"].append("Relocation is an explicit candidate path mapping, not proof of skill identity.")
    if match_moves:
        report["candidate_moves"] = sum(row["target_source_path"] != row["source_path"] for row in records)
        report["limitations"].append(
            "Unique folder names suggest moves only. Changes and missing entrypoints use the candidate paths."
        )
    if release_evidence is not None:
        report["release_evidence"] = release_evidence
    return report


def build_parser() -> argparse.ArgumentParser:
    """Define required comparison inputs and optional check-only operation.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the captures, repository, mapping and output path.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--repo", required=True)
    layout = parser.add_mutually_exclusive_group()
    layout.add_argument("--match-moves", action="store_true", help="Compare unambiguous same-named moved folders")
    layout.add_argument("--relocate", nargs=2, metavar=("OLD_PREFIX", "NEW_PREFIX"))
    parser.add_argument("--release", type=Path)
    parser.add_argument("--tag", type=Path)
    for name in ("old-commit", "old-tree", "new-commit", "new-tree"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Create or verify the deterministic tree comparison report.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process
        argument list.

    Returns
    -------
    int
        Zero on success and one for unreadable or inconsistent inputs.
    """
    args = build_parser().parse_args(argv)
    try:
        paths = {name: getattr(args, name) for name in ("lock", "old_commit", "old_tree", "new_commit", "new_tree")}
        if (args.release is None) != (args.tag is None):
            raise ValueError("release and tag evidence must be supplied together")
        if args.release is not None:
            paths.update(release=args.release, tag=args.tag)
        if any(args.output.resolve() == path.resolve() for path in paths.values()) or args.output.is_symlink():
            raise ValueError("Output must not replace an input or a symbolic link")
        inputs = {name: read_object(path) for name, path in paths.items()}
        report = compare(
            inputs["lock"][0],
            args.repo,
            inputs["old_commit"][0],
            inputs["old_tree"][0],
            inputs["new_commit"][0],
            inputs["new_tree"][0],
            {
                **{name: value[1] for name, value in inputs.items()},
                "tool": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            },
            match_moves=args.match_moves,
            relocation=tuple(args.relocate) if args.relocate is not None else None,
            release=inputs["release"][0] if "release" in inputs else None,
            tag=inputs["tag"][0] if "tag" in inputs else None,
        )
        expected = (json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
        if args.check:
            if args.output.stat().st_size != len(expected) or args.output.read_bytes() != expected:
                raise ValueError("Recorded comparison differs from verified inputs")
        else:
            if args.output.exists():
                raise ValueError("Comparison output already exists")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("xb") as destination:
                destination.write(expected)
        print(
            json.dumps(
                {
                    "ok": True,
                    "skills": report["skill_count"],
                    "changed": report["changed_skills"],
                    "missing_entrypoints": report["missing_new_entrypoints"],
                    **({"candidate_moves": report["candidate_moves"]} if args.match_moves else {}),
                }
            )
        )
        return 0
    except (OSError, EOFError, UnicodeError, ValueError, TypeError, KeyError, RecursionError) as error:
        print(json.dumps({"ok": False, "error": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
