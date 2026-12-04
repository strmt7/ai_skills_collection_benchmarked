#!/usr/bin/env python3
"""Collect bounded local Git facts for a source-linked changelog."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

OID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
COMPONENT = re.compile(r"[A-Za-z0-9_.-]+(?:%20[A-Za-z0-9_.-]+)*")
OUTPUT_LIMIT = 512 * 1024
MAX_COMMITS = 100
GIT_PATH_OVERRIDES = {
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_NAMESPACE",
    "GIT_SHALLOW_FILE",
    "GIT_GRAFT_FILE",
}


def canonical_remote(value: str) -> str | None:
    """Return a credential-free HTTPS link base for a supported Git forge.

    Parameters
    ----------
    value : str
        Origin remote or explicit repository URL.

    Returns
    -------
    str or None
        Canonical GitHub or Azure Repos URL, or None for an unsupported form.
    """
    if any(not 33 <= ord(character) <= 126 for character in value):
        return None
    if value.startswith(("git@github.com:", "git@ssh.dev.azure.com:")):
        value = "ssh://" + value.replace(":", "/", 1)
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.query or parts.fragment or not parts.path.startswith("/"):
        return None
    path = parts.path.removeprefix("/").removesuffix("/").removesuffix(".git").split("/")
    if any(not COMPONENT.fullmatch(part) or part in {".", ".."} for part in path):
        return None
    match (parts.scheme, parts.netloc.lower(), len(path)):
        case ("https", "github.com", 2) | ("ssh", "git@github.com", 2):
            return "https://github.com/" + "/".join(path)
        case ("https", "dev.azure.com", 4) if path[2] == "_git":
            return "https://dev.azure.com/" + "/".join(path)
        case ("ssh", "git@ssh.dev.azure.com", 4) if path[0] == "v3":
            _, organization, project, repo = path
            return f"https://dev.azure.com/{organization}/{project}/_git/{repo}"
    return None


def _git(repo: Path, *arguments: str, expected: tuple[int, ...] = (0,)) -> tuple[int, bytes]:
    invocation = ["git", "--no-pager", "-C", str(repo), *arguments]
    environment = {name: value for name, value in os.environ.items() if name not in GIT_PATH_OVERRIDES}
    environment.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
    deadline = monotonic() + 15
    with (
        subprocess.Popen(
            invocation, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
        ) as process,
        ThreadPoolExecutor(max_workers=1) as reader,
    ):
        assert process.stdout is not None
        pending = reader.submit(process.stdout.read, OUTPUT_LIMIT + 1)
        try:
            content = pending.result(timeout=max(0, deadline - monotonic()))
            if len(content) > OUTPUT_LIMIT:
                raise ValueError("Git output exceeded 512 KiB. Choose a narrower history range.")
            status = process.wait(timeout=max(0, deadline - monotonic()))
        except (TimeoutError, subprocess.TimeoutExpired):
            raise ValueError(f"Git {arguments[0]} exceeded its 15-second deadline.") from None
        finally:
            if process.poll() is None:
                process.kill()
    if status not in expected:
        raise ValueError(f"Git {arguments[0]} failed with status {status}.")
    return status, content


def _commit(repo: Path, value: str) -> str:
    if not value:
        raise ValueError("Commit references must be nonempty.")
    _, raw = _git(repo, "rev-parse", "--verify", "--end-of-options", value + "^{commit}")
    revision = raw.decode("ascii").strip()
    if not OID.fullmatch(revision):
        raise ValueError("Git did not return a full commit ID.")
    return revision


def collect(repo: Path, base: str | None, head: str, limit: int, remote: str | None = None) -> dict[str, object]:
    """Read exact local commit facts without modifying the checkout.

    Parameters
    ----------
    repo : Path
        Checkout or Git repository to read.
    base : str or None
        Optional ancestor excluded from the returned history.
    head : str
        Commit reference at the end of the selected history.
    limit : int
        Maximum number of commits to include, from 1 through 100.
    remote : str or None, optional
        Explicit repository link base. None uses the configured origin.

    Returns
    -------
    dict
        Resolved revision range, canonical repository URL, history limits,
        and exact commit IDs, author dates, names and subjects.

    Raises
    ------
    ValueError
        If the range, limit or Git output is invalid, or the process exceeds
        its output or time budget.
    OSError
        If Git cannot be started.
    """
    if type(limit) is not int or not 1 <= limit <= MAX_COMMITS:
        raise ValueError(f"Commit limit must be between 1 and {MAX_COMMITS}.")
    end = _commit(repo, head)
    start = _commit(repo, base) if base is not None else None
    _, shallow = _git(repo, "rev-parse", "--is-shallow-repository")
    shallow_status = shallow.strip()
    if shallow_status not in {b"true", b"false"}:
        raise ValueError("Git did not identify whether the repository is shallow.")
    if start is not None:
        ancestor, _ = _git(repo, "merge-base", "--is-ancestor", start, end, expected=(0, 1))
        if ancestor:
            raise ValueError("The base commit must be an ancestor of the head commit.")
    if remote is None:
        _, origin = _git(repo, "remote", "get-url", "origin", expected=(0, 2))
        remote = origin.decode("utf-8", errors="replace").strip()
    repository_url = canonical_remote(remote)
    _, raw = _git(
        repo,
        "log",
        "--no-show-signature",
        "--no-notes",
        "--no-decorate",
        "--encoding=UTF-8",
        "--topo-order",
        f"--max-count={limit + 1}",
        "--format=format:%H%x00%aI%x00%an%x00%s",
        "-z",
        f"{start}..{end}" if start else end,
        "--",
    )
    fields = raw.decode("utf-8").split("\0") if raw else []
    if len(fields) % 4:
        raise ValueError("Git returned an incomplete commit record.")
    records = []
    for offset in range(0, min(len(fields), limit * 4), 4):
        revision, author_date, author, subject = fields[offset : offset + 4]
        if not OID.fullmatch(revision):
            raise ValueError("Git returned an invalid commit ID.")
        records.append(
            {
                "commit": revision,
                "author_date": author_date,
                "author": author,
                "subject": subject,
                "commit_url": f"{repository_url}/commit/{revision}" if repository_url else None,
            }
        )
    return {
        "schema_version": 1,
        "base_revision": start,
        "head_revision": end,
        "repository_url": repository_url,
        "shallow": shallow_status == b"true",
        "truncated": len(fields) > limit * 4,
        "commits": records,
    }


def main(argv: list[str] | None = None) -> int:
    """Print one JSON evidence record.

    Parameters
    ----------
    argv : list of str or None
        Arguments to parse. None reads the process argument list.

    Returns
    -------
    int
        Zero when the requested history was collected.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Local Git repository")
    parser.add_argument("--base", help="Ancestor commit to exclude from the history")
    parser.add_argument("--head", default="HEAD", help="Last commit to include (default HEAD)")
    parser.add_argument("--limit", type=int, default=25, help="Maximum commits to include (default 25)")
    parser.add_argument("--repo-url", help="Explicit GitHub or Azure Repos link base")
    args = parser.parse_args(argv)
    try:
        report = collect(args.repo, args.base, args.head, args.limit, args.repo_url)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Changelog evidence unavailable. {error}\n")
    print(json.dumps(report, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
