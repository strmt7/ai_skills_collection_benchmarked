#!/usr/bin/env python3
"""Prepare a bound, verifiable UTF-8 corpus without executing or indexing inputs."""

from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import stat
import subprocess
from collections.abc import Iterator, Sequence
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from time import monotonic
from typing import Any

from _bootstrap_paths import publish_fresh_directory

MAX_FILE_BYTES = 4 * 1024 * 1024
GIT_INVENTORY_SECONDS = 60


def canonical_name(name: str) -> str:
    """Require a canonical repository-relative path.

    Parameters
    ----------
    name : str
        Path written with POSIX separators and without a drive or parent component.

    Returns
    -------
    str
        The admitted path, with its spelling preserved.

    Raises
    ------
    ValueError
        If the path is empty, absolute or requires normalization.
    """
    path = PurePosixPath(name)
    if (
        not name
        or name == "."
        or ":" in name
        or "\\" in name
        or path.is_absolute()
        or path.as_posix() != name
        or ".." in path.parts
    ):
        raise ValueError("input paths must be canonical relative POSIX paths")
    return name


def regular_file(root: Path, name: str) -> Path:
    """Locate an ordinary source file inside its verified root.

    Parameters
    ----------
    root : Path
        Resolved root of the source checkout or staged corpus tree.
    name : str
        Canonical repository-relative file path.

    Returns
    -------
    Path
        File path inside the root with link and reparse-point traversal checked.

    Raises
    ------
    ValueError
        If the name or file identity is invalid.
    OSError
        If the file or an ancestor cannot be inspected.
    """
    path = root / canonical_name(name)
    for part in (path, *path.parents):
        if part == root:
            break
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"symlink or reparse-point resource: {name}")
    if not path.resolve().is_relative_to(root) or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"nonregular or external resource: {name}")
    return path


def fingerprint(path: Path) -> tuple[str, int]:
    """Stream a file to measure its exact byte identity.

    Parameters
    ----------
    path : Path
        File to read in binary mode.

    Returns
    -------
    tuple[str, int]
        Hexadecimal SHA-256 and the byte count measured by the same read.
    """
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _git_records(
    command: list[str], prefixes: Sequence[str], environment: dict[str, str] | None, deadline: float
) -> Iterator[bytes]:
    """Split oversized argument lists within one inventory deadline."""
    args = [*command, "--", *prefixes]
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise subprocess.TimeoutExpired(args, GIT_INVENTORY_SECONDS)
    try:
        result = subprocess.run(args, env=environment, capture_output=True, timeout=remaining, check=True)
    except OSError as error:
        argument_limit = error.errno == errno.E2BIG or getattr(error, "winerror", None) == 206
        if not argument_limit or len(prefixes) < 2:
            raise
        midpoint = len(prefixes) // 2
        yield from _git_records(command, prefixes[:midpoint], environment, deadline)
        yield from _git_records(command, prefixes[midpoint:], environment, deadline)
        return
    if result.stderr.strip():
        raise ValueError("incomplete Git file inventory: diagnostics reported; corpus preparation refused")
    if result.stdout and not result.stdout.endswith(b"\0"):
        raise ValueError("incomplete Git file inventory: unterminated tagged record")
    yield from result.stdout.split(b"\0")[:-1]


def git_files(root: Path, prefixes: Sequence[str] = ()) -> list[str]:
    """Read the present source paths selected by the checkout’s Git rules.

    Parameters
    ----------
    root : Path
        Git checkout supplying tracked files and unignored untracked files.
    prefixes : Sequence[str]
        Literal repository-relative paths. An empty sequence selects the full checkout.

    Returns
    -------
    list[str]
        Sorted canonical file paths with deleted entries removed.

    Raises
    ------
    ValueError
        If Git reports diagnostics or an incomplete path record.
    OSError
        If Git cannot start.
    subprocess.SubprocessError
        If the Git inventory command fails or times out.
    """
    command = ["git", "-c", "core.longpaths=true", "-C", str(root)]
    environment = None
    if prefixes:
        command.append("--literal-pathspecs")
        environment = os.environ.copy()
        environment.pop("GIT_GLOB_PATHSPECS", None)
        environment.pop("GIT_ICASE_PATHSPECS", None)
    command.extend(
        [
            "ls-files",
            "-z",
            "-t",
            "--cached",
            "--others",
            "--exclude-standard",
            "--deleted",
        ]
    )
    present: set[str] = set()
    deleted: set[str] = set()
    for record in _git_records(command, prefixes, environment, monotonic() + GIT_INVENTORY_SECONDS):
        tag, separator, raw_name = record.partition(b" ")
        if not separator or tag not in {b"H", b"S", b"M", b"R", b"?"}:
            raise ValueError("incomplete Git file inventory: unexpected tagged record")
        name = canonical_name(raw_name.decode("utf-8"))
        (deleted if tag == b"R" else present).add(name)
    return sorted(present - deleted)


def inventory(root: Path, prefixes: list[str]) -> dict[str, Any]:
    """Fingerprint the complete explicitly selected corpus inputs.

    Parameters
    ----------
    root : Path
        Resolved Git checkout whose current file bytes supply the corpus.
    prefixes : list[str]
        Repository-relative files or directories to include. Select at least one.

    Returns
    -------
    dict[str, Any]
        Manifest with admitted prefixes, file hashes, sizes and exclusion reasons.

    Raises
    ------
    ValueError
        If a source changes while reading or there is no indexable UTF-8 text.
    """
    prefixes = sorted({canonical_name(prefix) for prefix in prefixes})
    if not prefixes:
        raise ValueError("select at least one explicit input prefix")
    if any(prefix == ".venv" or prefix.startswith(".venv/") for prefix in prefixes):
        raise ValueError("corpus inputs may not include local .venv state")
    records: dict[str, Any] = {}
    for name in git_files(root, prefixes):
        if not any(name == prefix or name.startswith(prefix + "/") for prefix in prefixes):
            continue
        path = regular_file(root, name)
        digest, size = fingerprint(path)
        reason = None
        if size > MAX_FILE_BYTES:
            reason = "larger_than_4_mib"
        else:
            with path.open("rb") as stream:
                data = stream.read(size + 1)
            if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"input changed while reading: {name}")
            if b"\0" in data:
                reason = "contains_nul"
            else:
                try:
                    data.decode("utf-8")
                except UnicodeDecodeError:
                    reason = "not_utf8"
        records[name] = {"sha256": digest, "bytes": size, "excluded_reason": reason}
    if not records or not any(record["excluded_reason"] is None for record in records.values()):
        raise ValueError("the selected corpus contains no indexable text")
    return {"schema_version": 1, "source_root": str(root), "prefixes": prefixes, "files": records}


def checked_output(root: Path, output: Path) -> Path:
    # Corpus state is local and deliberately outside the selected source inputs.
    # Restrict it to the repository's ignored workspace, never a home/global index.
    """Resolve an allowed destination inside the checkout’s local workspace.

    Parameters
    ----------
    root : Path
        Resolved source checkout containing the ignored ``.venv`` workspace.
    output : Path
        Candidate corpus or receipt path, including its destination filename if needed.

    Returns
    -------
    Path
        Resolved path strictly below the checkout’s ``.venv`` directory.

    Raises
    ------
    ValueError
        If the destination is outside the workspace or an existing component is linked.
    """
    destination = output.resolve()
    state_root = root / ".venv"
    if not destination.is_relative_to(state_root) or destination == state_root:
        raise ValueError("output must be a child of the source repository's .venv directory")
    cursor = output.absolute()
    while cursor != root and cursor != cursor.parent:
        if cursor.exists() and (cursor.is_symlink() or getattr(cursor.lstat(), "st_file_attributes", 0) & 0x400):
            raise ValueError("output may not traverse symlinks or reparse points")
        cursor = cursor.parent
    return destination


def corpus_errors(output: Path, expected: dict[str, Any]) -> list[str]:
    """Compare a copied corpus tree with a verified input manifest.

    Parameters
    ----------
    output : Path
        Directory containing the staged or published ``tree``.
    expected : dict[str, Any]
        Input manifest with exact byte fingerprints and excluded entries.

    Returns
    -------
    list[str]
        Missing, unexpected, changed and invalid resource diagnostics.

    Notes
    -----
    The provider’s top-level ``.cocoindex_code`` directory is ignored.
    """
    errors = []
    tree = output / "tree"
    names: set[str] = set()
    if not tree.is_dir() or tree.is_symlink():
        return ["corpus tree is missing or is a symlink"]

    def walk_error(error: OSError) -> None:
        raise error

    for directory, children, files in os.walk(tree, followlinks=False, onerror=walk_error):
        # CocoIndex owns only this explicit state directory, not source resources.
        if Path(directory) == tree:
            children[:] = [name for name in children if name != ".cocoindex_code"]
        for child in tuple(children):
            child_path = Path(directory) / child
            if child_path.is_symlink() or getattr(child_path.lstat(), "st_file_attributes", 0) & 0x400:
                errors.append(f"nonregular corpus directory: {child_path.relative_to(tree).as_posix()}")
                children.remove(child)
        names.update((Path(directory) / name).relative_to(tree).as_posix() for name in files)
    wanted = {name for name, record in expected["files"].items() if record["excluded_reason"] is None}
    errors.extend(f"missing corpus resource: {name}" for name in sorted(wanted - names))
    errors.extend(f"unexpected corpus resource: {name}" for name in sorted(names - wanted))
    for name in sorted(names & wanted):
        try:
            digest, size = fingerprint(regular_file(tree, name))
            if (digest, size) != (expected["files"][name]["sha256"], expected["files"][name]["bytes"]):
                errors.append(f"changed corpus resource: {name}")
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
    return errors


def prepare(root: Path, output: Path, prefixes: list[str], *, check: bool) -> dict[str, Any]:
    """Stage a verified corpus or check the binding of an existing corpus.

    Parameters
    ----------
    root : Path
        Git checkout containing the selected sources.
    output : Path
        Corpus location under the checkout's ignored controller state.
    prefixes : list[str]
        Explicit relative source paths or directory prefixes.
    check : bool
        Compare the complete inventory and copied bytes without writes.

    Returns
    -------
    dict[str, Any]
        Validation result, selected and text counts, and exclusions.

    Raises
    ------
    ValueError
        If the scope or source identity changes or the corpus cannot be bound.
    OSError
        If inputs or output cannot be accessed or the destination already exists.
    """
    root = root.resolve(strict=True)
    output = checked_output(root, output)
    expected = inventory(root, prefixes)
    errors = []
    if check:
        manifest_path = regular_file(output, "manifest.json")
        recorded = json.loads(manifest_path.read_text(encoding="utf-8"))
        if recorded != expected:
            errors.append("source inventory or binding changed; prepare a new corpus")
        errors.extend(corpus_errors(output, expected))
    else:
        if output.exists():
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), os.fspath(output))
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".corpus-build-", dir=output.parent) as temporary:
            staged = Path(temporary) / "corpus"
            tree = staged / "tree"
            tree.mkdir(parents=True)
            for name, record in expected["files"].items():
                if record["excluded_reason"] is not None:
                    continue
                with regular_file(root, name).open("rb") as stream:
                    data = stream.read(record["bytes"] + 1)
                if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
                    raise ValueError(f"input changed before copying: {name}")
                target = tree / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            if inventory(root, prefixes) != expected:
                raise ValueError("source inventory changed during preparation")
            errors.extend(corpus_errors(staged, expected))
            if not errors:
                (staged / "manifest.json").write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8")
                publish_fresh_directory(staged, output)
    return {
        "ok": not errors,
        "errors": errors,
        "selected_files": len(expected["files"]),
        "text_files": sum(record["excluded_reason"] is None for record in expected["files"].values()),
        "excluded_files": {
            name: record["excluded_reason"] for name, record in expected["files"].items() if record["excluded_reason"]
        },
    }


def build_parser() -> argparse.ArgumentParser:
    """Define the corpus source, destination and verification arguments.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the explicit source selection and command mode.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--prefix", action="append", required=True, help="Explicit repository-relative input path; repeatable."
    )
    parser.add_argument(
        "--check", action="store_true", help="Verify binding, full selected inventory and copied bytes without writing."
    )
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Report the result of corpus preparation or read-only verification.

    Parameters
    ----------
    argv : list[str] or None
        Arguments to parse. None reads the process argument list.

    Returns
    -------
    int
        Zero for a verified corpus or one after reporting a failure.

    Notes
    -----
    Standard output contains a short disposition or the complete result with
    ``--json``. The command prepares source files for a separate index operation.
    """
    args = build_parser().parse_args(argv)
    try:
        result = prepare(args.root, args.output, args.prefix, check=args.check)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        result = {"ok": False, "errors": [str(exc)]}
    print(
        json.dumps(result, indent=2)
        if args.json
        else ("OK: verified corpus" if result["ok"] else "ERROR: " + "; ".join(result["errors"]))
    )
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
