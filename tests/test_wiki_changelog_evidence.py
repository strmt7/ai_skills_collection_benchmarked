"""Exercise the portable evidence collector through real local Git commands."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "included/improved/skills/wiki-changelog-evidence/scripts/collect_changelog.py"
)


def git(repo: Path, *args: str, input_text: str | None = None) -> str:
    env = {
        **os.environ,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "Fixture Author",
        "GIT_COMMITTER_NAME": "Fixture Author",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        "GIT_AUTHOR_DATE": "2026-12-01T10:20:30Z",
        "GIT_COMMITTER_DATE": "2026-12-01T10:20:30Z",
    }
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_text,
        env=env,
        encoding="utf-8",
        capture_output=True,
        check=True,
        timeout=15,
    )
    return result.stdout.strip()


@pytest.fixture(params=["sha1", "sha256"])
def history(tmp_path: Path, request: pytest.FixtureRequest) -> tuple[Path, str, str, str]:
    repo = tmp_path / "release notes Δ"
    repo.mkdir()
    git(repo, "init", "--quiet", "--initial-branch=main", f"--object-format={request.param}")
    revisions = []
    for subject in ("Begin work", "Add support for café labels", "Fix `--output` handling"):
        git(repo, "commit", "--quiet", "--allow-empty", "-m", subject)
        revisions.append(git(repo, "rev-parse", "HEAD"))
    return repo, revisions[0], revisions[1], revisions[2]


def run(repo: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(SCRIPT), "--repo", str(repo), *args],
        capture_output=True,
        check=False,
        timeout=30,
    )


def test_exact_range_local_origin_and_truncation(history):
    repo, first, second, third = history
    result = run(repo, "--base", first[:12], "--head", third[:12])
    assert result.returncode == 0 and result.stderr == b""
    report = json.loads(result.stdout)
    assert report["base_revision"] == first and report["head_revision"] == third
    assert report["repository_url"] is None and report["truncated"] is report["shallow"] is False
    assert [row["commit"] for row in report["commits"]] == [third, second]
    assert [row["subject"] for row in report["commits"]] == ["Fix `--output` handling", "Add support for café labels"]
    assert all(row["commit_url"] is None and row["author"] == "Fixture Author" for row in report["commits"])
    limited = json.loads(run(repo, "--base", first, "--limit", "1").stdout)
    assert limited["truncated"] and [row["commit"] for row in limited["commits"]] == [third]
    identical = json.loads(run(repo, "--base", third).stdout)
    assert identical["commits"] == [] and identical["truncated"] is False
    assert git(repo, "branch", "--format", "%(refname:short)") == "main"
    assert git(repo, "status", "--porcelain") == ""


def test_commit_links_use_supported_origins_and_keep_credentials_out(history):
    repo, _, _, third = history
    git(repo, "remote", "add", "origin", "git@github.com:example/project.git")
    output = run(repo, "--limit", "1")
    assert output.returncode == 0
    assert json.loads(output.stdout)["commits"][0]["commit_url"] == f"https://github.com/example/project/commit/{third}"
    explicit = run(repo, "--limit", "1", "--repo-url", "git@ssh.dev.azure.com:v3/example/Project%20Name/project")
    assert explicit.returncode == 0
    azure = f"https://dev.azure.com/example/Project%20Name/_git/project/commit/{third}"
    assert json.loads(explicit.stdout)["commits"][0]["commit_url"] == azure
    git(repo, "remote", "set-url", "origin", "https://fixture-user:fixture-value@github.com/example/project")
    protected = run(repo, "--limit", "1")
    assert protected.returncode == 0 and b"fixture-value" not in protected.stdout + protected.stderr
    assert json.loads(protected.stdout)["commits"][0]["commit_url"] is None


def test_unrelated_base_and_invalid_limit_leave_no_partial_output(history):
    repo, _, _, third = history
    tree = git(repo, "rev-parse", f"{third}^{{tree}}")
    unrelated = git(repo, "commit-tree", tree, input_text="Separate source snapshot\n")
    for args, message in ((["--base", unrelated], b"must be an ancestor"), (["--limit", "101"], b"between 1 and 100")):
        failed = run(repo, *args)
        assert failed.returncode == 1 and failed.stdout == b"" and message in failed.stderr


def test_oversized_git_output_fails_before_printing_partial_evidence(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "--quiet", "--initial-branch=main")
    git(repo, "commit", "--quiet", "--allow-empty", "-F", "-", input_text="x" * (513 * 1024) + "\n")
    failed = run(repo, "--limit", "1")
    assert failed.returncode == 1 and failed.stdout == b"" and b"exceeded 512 KiB" in failed.stderr
    assert git(repo, "status", "--porcelain") == ""


def test_explicit_repository_ignores_ambient_git_directory_and_reports_shallow_history(history, tmp_path, monkeypatch):
    repo, _, _, third = history
    detached = tmp_path / "shallow"
    git(tmp_path, "clone", "--quiet", "--depth", "1", repo.as_uri(), str(detached))
    monkeypatch.setenv("GIT_DIR", str(repo / ".git"))
    result = run(detached)
    assert result.returncode == 0
    report = json.loads(result.stdout)
    assert report["shallow"] and report["truncated"] is False
    assert [row["commit"] for row in report["commits"]] == [third]
