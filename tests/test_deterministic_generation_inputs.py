"""Exercise deterministic generation metadata with exact Git and environment inputs."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from _lib_b import determinism


def test_catalog_commit_ignores_a_pin_with_a_trailing_line_break(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    old_pin = "b" * 40
    monkeypatch.setenv("CATALOG_COMMIT", "a" * 40 + "\n")
    assert determinism.resolve_catalog_commit(root=tmp_path, existing_manifest_value=old_pin) == old_pin
    monkeypatch.setenv("CATALOG_COMMIT", "c" * 40)
    assert determinism.resolve_catalog_commit(root=tmp_path, existing_manifest_value=old_pin) == "c" * 40


def test_timestamp_resolves_git_fallback_only_when_needed(monkeypatch: pytest.MonkeyPatch):
    invoked = []

    def fallback():
        invoked.append(True)
        return 2

    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1")
    existing = "2026-01-01T00:00:00Z"
    assert (
        determinism.resolve_timestamp(existing_manifest_value=existing, fallback_epoch=fallback)
        == "1970-01-01T00:00:01Z"
    )
    monkeypatch.delenv("SOURCE_DATE_EPOCH")
    assert determinism.resolve_timestamp(existing_manifest_value=existing, fallback_epoch=fallback) == existing
    assert not invoked
    assert determinism.resolve_timestamp(fallback_epoch=fallback) == "1970-01-01T00:00:02Z"
    assert invoked == [True]


def test_git_timestamp_matches_a_literal_path_with_brackets(tmp_path: Path):
    def git(*args: str, epoch: int | None = None) -> None:
        environment = dict(os.environ)
        if epoch is not None:
            environment.update(GIT_AUTHOR_DATE=f"@{epoch} +0000", GIT_COMMITTER_DATE=f"@{epoch} +0000")
        subprocess.run(
            ["git", "-C", str(tmp_path), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
            capture_output=True,
            timeout=15,
            env=environment,
            check=True,
        )

    git("init", "--initial-branch=main")
    literal = tmp_path / "timestamp[ab].txt"
    literal.write_text("literal path\n", encoding="utf-8")
    git("--literal-pathspecs", "add", "--", literal.name)
    git("commit", "-m", "Add literal path", epoch=1760000000)
    similar = tmp_path / "timestampa.txt"
    similar.write_text("similar path\n", encoding="utf-8")
    git("add", "--", similar.name)
    git("commit", "-m", "Add similar path", epoch=1760000010)

    assert determinism.git_latest_commit_epoch_for(tmp_path, [literal]) == 1760000000
    assert determinism.git_latest_commit_epoch_for(tmp_path, [literal, similar]) == 1760000010
