"""Logic tests for tools/validate_source_lock.py.

Exercises the real source_lock.json + mirror tree. These are end-to-end tests:
a failure here means the tool's invariants or the committed data drifted, not
that a mock was misconfigured.
"""

from __future__ import annotations

import importlib
import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

validate_source_lock = importlib.import_module("validate_source_lock")  # tools/ on sys.path via conftest


def test_git_source_read_enables_long_paths(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    commands: list[list[str]] = []

    def run(command, **kwargs):
        commands.append(command)
        return subprocess.CompletedProcess(command, 0, "clean\n", "")

    monkeypatch.setattr(validate_source_lock.subprocess, "run", run)
    assert validate_source_lock.run_git(tmp_path, "status", "--short") == "clean"
    assert commands[0][:3] == ["git", "-c", "core.longpaths=true"]


def test_git_source_read_has_a_bounded_timeout(monkeypatch, tmp_path):
    def expire(command, *, timeout, **_kwargs):
        assert timeout == 60
        raise subprocess.TimeoutExpired(command, timeout)

    monkeypatch.setattr(validate_source_lock.subprocess, "run", expire)
    with pytest.raises(RuntimeError, match="timed out.*after 60s"):
        validate_source_lock.run_git(tmp_path, "status", "--short")


def test_git_source_read_rejects_success_with_diagnostics(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        validate_source_lock.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command, 0, "partial\n", "warning: cannot read attributes"
        ),
    )
    with pytest.raises(RuntimeError, match="diagnostics"):
        validate_source_lock.run_git(tmp_path, "status", "--short")


def test_default_invocation_runs_clean():
    """No-args invocation must succeed on a fresh clone and report mirror checks."""
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = validate_source_lock.main([])
    assert rc == 0, f"stderr: {err.getvalue()}"
    assert "OK:" in out.getvalue()
    assert "mirror_skills=" in out.getvalue()


def test_json_mode_emits_valid_envelope():
    out = io.StringIO()
    with redirect_stdout(out):
        rc = validate_source_lock.main(["--json"])
    assert rc == 0
    payload = json.loads(out.getvalue())
    for key in (
        "mode",
        "ok",
        "errors",
        "checked_sources",
        "checked_source_skills",
        "checked_mirror_skills",
        "source_root",
    ):
        assert key in payload, f"missing key {key!r} in JSON envelope"
    assert payload["ok"] is True
    assert payload["errors"] == []
    assert payload["mode"] == "offline"
    assert payload["checked_mirror_skills"] > 0


def test_missing_source_root_env_var_does_not_break_offline(monkeypatch):
    monkeypatch.delenv("AI_SKILL_SOURCE_ROOT", raising=False)
    assert validate_source_lock.resolve_source_root(None) is None


def test_env_var_pointing_at_nonexistent_dir_fails_live_validation(monkeypatch, tmp_path, capsys):
    missing = tmp_path / "missing-checkouts"
    monkeypatch.setenv("AI_SKILL_SOURCE_ROOT", str(missing))
    assert validate_source_lock.resolve_source_root(None) == missing.resolve()
    assert validate_source_lock.main(["--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["mode"] == "live" and report["source_root"] == str(missing.resolve())
    assert "does not exist" in report["errors"][0]


def test_invalid_portable_lock_is_reported_before_reading_checkouts(monkeypatch, tmp_path, capsys):
    lock = {
        "lock_version": 2,
        "hash_algorithm": "sha256",
        "source_root": str(tmp_path),
        "sources": [{"repo": "a/a", "origin_url": "/local/a", "local_dir": "../outside", "skills": None}],
    }
    path = tmp_path / "bad-lock.json"
    path.write_text(json.dumps(lock), encoding="utf-8")

    def unexpected_read(*_):
        pytest.fail("invalid checkout binding was used")

    monkeypatch.setattr(validate_source_lock, "run_git", unexpected_read)
    assert validate_source_lock.main(["--lock", str(path), "--source-root", str(tmp_path), "--json"]) == 1
    errors = "\n".join(json.loads(capsys.readouterr().out)["errors"])
    for message in ("portable source lock contains local fields", "local_dir", "origin_url", "skills must be a list"):
        assert message in errors


def test_explicit_source_root_is_used_even_if_missing(monkeypatch, tmp_path):
    monkeypatch.delenv("AI_SKILL_SOURCE_ROOT", raising=False)
    # An explicitly passed path is always resolved (the user asked for live mode).
    missing = tmp_path / "missing-checkouts"
    result = validate_source_lock.resolve_source_root(str(missing))
    assert result == missing.resolve()


@pytest.mark.parametrize("contents", [None, b"{", b"\xff", "directory"])
def test_json_mode_reports_unreadable_or_invalid_locks(monkeypatch, tmp_path, capsys, contents):
    monkeypatch.delenv("AI_SKILL_SOURCE_ROOT", raising=False)
    path = tmp_path / "source_lock.json"
    if contents == "directory":
        path.mkdir()
    elif contents is not None:
        path.write_bytes(contents)

    assert validate_source_lock.main(["--lock", str(path), "--json"]) == 1
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert report["mode"] == "offline" and report["ok"] is False
    assert report["checked_mirror_skills"] == 0
    expected_path = repr(str(path)) if contents is None else str(path)
    assert len(report["errors"]) == 1 and expected_path in report["errors"][0]
    assert captured.err == ""


def test_unsupported_version_is_reported(tmp_path):
    bad_lock = {"lock_version": 999, "hash_algorithm": "sha256", "sources": []}
    path = tmp_path / "bad_lock.json"
    path.write_text(json.dumps(bad_lock), encoding="utf-8")
    err = io.StringIO()
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = validate_source_lock.main(["--lock", str(path)])
    assert rc == 1
    combined = err.getvalue()
    assert "unsupported lock_version" in combined


def test_duplicate_skill_id_is_reported(tmp_path):
    lock = {
        "lock_version": 1,
        "hash_algorithm": "sha256",
        "sources": [
            {
                "repo": "a/a",
                "origin_url": "",
                "local_dir": "a",
                "commit_sha": "x",
                "tree_sha": "y",
                "skill_count": 1,
                "skills": [{"id": "dup-id", "source_path": "p", "skill_file_sha256": "f", "skill_dir_sha256": "d"}],
            },
            {
                "repo": "b/b",
                "origin_url": "",
                "local_dir": "b",
                "commit_sha": "x",
                "tree_sha": "y",
                "skill_count": 1,
                "skills": [{"id": "dup-id", "source_path": "p", "skill_file_sha256": "f", "skill_dir_sha256": "d"}],
            },
        ],
    }
    path = tmp_path / "dup_lock.json"
    path.write_text(json.dumps(lock), encoding="utf-8")
    err = io.StringIO()
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = validate_source_lock.main(["--lock", str(path)])
    assert rc == 1
    assert "duplicate skill id 'dup-id'" in err.getvalue()


def test_skill_count_mismatch_is_reported(tmp_path):
    lock = {
        "lock_version": 1,
        "hash_algorithm": "sha256",
        "sources": [
            {
                "repo": "a/a",
                "origin_url": "",
                "local_dir": "a",
                "commit_sha": "x",
                "tree_sha": "y",
                "skill_count": 99,  # wrong
                "skills": [{"id": "one", "source_path": "p", "skill_file_sha256": "f", "skill_dir_sha256": "d"}],
            },
        ],
    }
    path = tmp_path / "bad_count.json"
    path.write_text(json.dumps(lock), encoding="utf-8")
    err = io.StringIO()
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = validate_source_lock.main(["--lock", str(path)])
    assert rc == 1
    assert "skill_count != len(skills)" in err.getvalue()


def test_missing_required_skill_field_is_reported(tmp_path):
    lock = {
        "lock_version": 1,
        "hash_algorithm": "sha256",
        "sources": [
            {
                "repo": "a/a",
                "origin_url": "",
                "local_dir": "a",
                "commit_sha": "x",
                "tree_sha": "y",
                "skill_count": 1,
                "skills": [{"id": "one", "source_path": "p"}],  # missing file/dir hashes
            },
        ],
    }
    path = tmp_path / "bad_skill.json"
    path.write_text(json.dumps(lock), encoding="utf-8")
    err = io.StringIO()
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = validate_source_lock.main(["--lock", str(path)])
    assert rc == 1
    assert "missing field" in err.getvalue()


def test_live_validation_requires_the_declared_git_root(monkeypatch, tmp_path, capsys):
    root = tmp_path / "source workspace"
    sources = root / "staged"
    candidate = sources / "candidate"
    skill_file = candidate / "skills/example/SKILL.md"
    skill_file.parent.mkdir(parents=True)
    skill_file.write_text(
        "---\nname: example\ndescription: An input fixture.\n---\n# Workflow\n",
        encoding="utf-8",
        newline="\n",
    )

    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-C",
                str(root),
                "-c",
                "core.longpaths=true",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "commit.gpgSign=false",
                *args,
            ],
            text=True,
            timeout=10,
        ).strip()

    origin = "https://github.com/example/example.git"
    git("init", "--initial-branch=main")
    git("remote", "add", "origin", origin)
    git("add", "--", "staged")
    git("commit", "-m", "Add fixture skill")
    skill = {
        "id": "example",
        "source_path": "skills/example/SKILL.md",
        "skill_file_sha256": validate_source_lock.build_catalog.sha256_file(skill_file),
        "skill_dir_sha256": validate_source_lock.build_catalog.sha256_tree(skill_file.parent),
    }
    source = {
        "repo": "example/example",
        "origin_url": origin,
        "local_dir": candidate.name,
        "commit_sha": git("rev-parse", "HEAD"),
        "tree_sha": git("rev-parse", "HEAD^{tree}"),
        "skill_count": 1,
        "skills": [skill],
    }
    lock_path = tmp_path / "source_lock.json"
    lock = {"lock_version": 2, "hash_algorithm": "sha256", "sources": [source]}
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    monkeypatch.setattr(validate_source_lock, "ROOT", tmp_path)
    generator = validate_source_lock.build_catalog
    monkeypatch.setattr(generator, "ROOT", tmp_path)
    monkeypatch.setattr(generator, "SOURCE_ROOT", sources)
    generator_sources = [
        {
            "repo": source["repo"],
            "dir": candidate.name,
            "tier": "reference",
            "group": "Fixture",
            "policy": "Fixture pin",
        }
    ]
    with pytest.raises(ValueError, match="source checkout root differs"):
        generator.collect(generator_sources)
    command = ["--lock", str(lock_path), "--strict", "--json"]
    assert validate_source_lock.main([*command, "--source-root", str(sources)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["checked_sources"] == result["checked_source_skills"] == 0
    assert len(result["errors"]) == 1 and "source checkout root differs" in result["errors"][0]

    linked_sources = tmp_path / "linked sources"
    linked_sources.mkdir()
    worktree = linked_sources / candidate.name
    git("worktree", "add", "--detach", str(worktree), "HEAD")
    assert (worktree / ".git").is_file()
    skill["source_path"] = "staged/candidate/skills/example/SKILL.md"
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    assert validate_source_lock.main([*command, "--source-root", str(linked_sources)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["checked_sources"] == result["checked_source_skills"] == 1
    monkeypatch.setattr(generator, "SOURCE_ROOT", linked_sources)
    [entry] = generator.collect(generator_sources)
    [linked] = generator.build_source_lock([entry], generator_sources)["sources"]
    assert linked["local_dir"] == source["local_dir"]
    assert linked["origin_url"] == origin and linked["commit_sha"] == source["commit_sha"]
    assert linked["skills"][0]["source_path"] == skill["source_path"]

    skill["source_path"] = "../unlisted/SKILL.md"
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    assert validate_source_lock.main([*command, "--source-root", str(linked_sources)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["checked_sources"] == 1 and result["checked_source_skills"] == 0
    assert len(result["errors"]) == 1 and "invalid upstream skill path" in result["errors"][0]


@pytest.mark.parametrize(
    ("fault", "message"),
    [
        ("missing", "missing catalog entry for locked skill"),
        ("duplicate", "duplicate catalog skill id"),
        ("wrong-envelope", "catalog must be an array of skill entries"),
        ("wrong-id", "catalog entries must have a text skill id"),
        ("missing-path", "catalog entry must declare a mirror path"),
        ("absolute-path", "invalid mirror path"),
        ("parent-path", "invalid mirror path"),
    ],
)
def test_source_lock_reports_catalog_identity_errors(monkeypatch, tmp_path, capsys, fault, message):
    lock = json.loads(validate_source_lock.DEFAULT_LOCK.read_bytes())
    source = next(row for row in lock["sources"] if row["skills"] and not row.get("preserved_notice"))
    skill = source["skills"][0]
    catalog = {"id": skill["id"], "mirrored_path": "included/skills/example"}
    entries = {
        "missing": [],
        "duplicate": [catalog, catalog],
        "wrong-envelope": {"skills": [catalog]},
        "wrong-id": [{**catalog, "id": 8}],
        "missing-path": [{"id": skill["id"]}],
        "absolute-path": [{**catalog, "mirrored_path": str(tmp_path.parent / "unlisted")}],
        "parent-path": [{**catalog, "mirrored_path": "../unlisted"}],
    }
    lock["sources"] = [{**source, "skill_count": 1, "skills": [skill]}]
    data = tmp_path / "data"
    data.mkdir()
    lock_path = data / "source_lock.json"
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    (data / "skills_catalog.json").write_text(json.dumps(entries[fault]), encoding="utf-8")
    monkeypatch.setattr(validate_source_lock, "ROOT", tmp_path)
    monkeypatch.delenv("AI_SKILL_SOURCE_ROOT", raising=False)

    assert validate_source_lock.main(["--lock", str(lock_path), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is False
    assert report["checked_mirror_skills"] == 0
    assert len(report["errors"]) == 1 and message in report["errors"][0]


def test_mirror_hash_check_is_stable_across_runs():
    """Running the validator twice must produce the same exit code and same JSON envelope
    (proves the lock + mirror + portable-hash triple is internally deterministic)."""

    def capture():
        out = io.StringIO()
        with redirect_stdout(out):
            rc = validate_source_lock.main(["--json"])
        return rc, out.getvalue()

    rc1, body1 = capture()
    rc2, body2 = capture()
    assert rc1 == rc2 == 0
    assert body1 == body2


def _standalone_lock():
    """Create a structurally valid lock without a local catalog or source checkout."""
    return {
        "lock_version": 2,
        "hash_algorithm": "sha256",
        "sources": [
            {
                "repo": "example/previous-name",
                "origin_url": "https://github.com/example/current-name.git",
                "local_dir": "example",
                "commit_sha": "a" * 40,
                "tree_sha": "b" * 40,
                "skill_count": 1,
                "skills": [
                    {
                        "id": "example",
                        "source_path": "skills/example/SKILL.md",
                        "skill_file_sha256": "c" * 64,
                        "skill_dir_sha256": "d" * 64,
                    }
                ],
            }
        ],
    }


def test_standalone_lock_accepts_exact_hashes_and_renamed_origin(monkeypatch, tmp_path, capsys):
    lock = tmp_path / "source_lock.json"
    lock.write_text(json.dumps(_standalone_lock()), encoding="utf-8")
    monkeypatch.setattr(validate_source_lock, "ROOT", tmp_path)
    monkeypatch.delenv("AI_SKILL_SOURCE_ROOT", raising=False)
    assert validate_source_lock.main(["--lock", str(lock), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] and result["errors"] == [] and result["checked_mirror_skills"] == 0


@pytest.mark.parametrize(
    ("container", "field", "value", "message"),
    [
        ("source", "commit_sha", "a" * 39, "40-character Git object ID"),
        ("source", "tree_sha", "b" * 39 + "z", "40-character Git object ID"),
        ("source", "commit_sha", "A" * 40, "40-character Git object ID"),
        ("skill", "skill_file_sha256", "c" * 63, "64-character SHA-256 digest"),
        ("skill", "skill_dir_sha256", "d" * 63 + "z", "64-character SHA-256 digest"),
        ("skill", "skill_file_sha256", "C" * 64, "64-character SHA-256 digest"),
        ("source", "repo", "", "missing field"),
        ("skill", "id", " ", "missing field"),
        ("skill", "source_path", "", "missing field"),
    ],
)
def test_standalone_lock_rejects_malformed_identity_before_mirror_checks(
    monkeypatch, tmp_path, capsys, container, field, value, message
):
    data = _standalone_lock()
    source = data["sources"][0]
    row = source if container == "source" else source["skills"][0]
    row[field] = value
    lock = tmp_path / "source_lock.json"
    lock.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(validate_source_lock, "ROOT", tmp_path)
    monkeypatch.delenv("AI_SKILL_SOURCE_ROOT", raising=False)

    def unexpected_mirror_check(*_args):
        pytest.fail("structurally invalid lock reached mirror validation")

    monkeypatch.setattr(validate_source_lock, "validate_mirrors", unexpected_mirror_check)
    assert validate_source_lock.main(["--lock", str(lock), "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["ok"] and result["checked_mirror_skills"] == 0
    assert len(result["errors"]) == 1 and field in result["errors"][0] and message in result["errors"][0]
