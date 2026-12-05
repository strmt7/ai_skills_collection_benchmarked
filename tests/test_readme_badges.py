from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import update_readme_badges as badges

ROOT = Path(__file__).resolve().parents[1]


def test_required_tool_and_codecov_badges_match_reference_contract() -> None:
    metadata = json.loads((ROOT / ".github/readme_badges.json").read_text(encoding="utf-8"))
    badges = {item["alt"]: item for item in metadata["badges"]}
    assert (
        badges["Codecov"]["image"] == "https://img.shields.io/codecov/c/github/{repo_path}?label=Codecov&logo=codecov"
    )
    assert badges["Codecov"]["target"] == "https://codecov.io/gh/{repo_path}"
    for name, repository in [
        ("cocoindex-code", "cocoindex-io/cocoindex-code"),
        ("caveman", "JuliusBrussee/caveman"),
        ("crawl4ai", "unclecode/crawl4ai"),
    ]:
        assert (
            badges[name]["image"]
            == f"https://img.shields.io/static/v1?label=&message={name}&color=555&logo=github&logoColor=white"
        )
        assert badges[name]["target"] == "https://github.com/" + repository


KARPATHY_BADGE_URL = (
    "https://img.shields.io/static/v1?label=&message=andrej-karpathy-skills&color=555&logo=github&logoColor=white"
)


def test_readme_badge_block_matches_generator() -> None:
    result = subprocess.run(
        [sys.executable, "tools/update_readme_badges.py", "--check"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_readme_uses_github_logo_static_karpathy_badge() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "<!-- BEGIN GENERATED BADGES -->" in readme
    assert "<!-- END GENERATED BADGES -->" in readme
    assert "[![andrej-karpathy-skills](" in readme
    assert KARPATHY_BADGE_URL in readme
    assert "https://github.com/multica-ai/andrej-karpathy-skills" in readme
    assert "https://img.shields.io/badge/andrej-karpathy-skills" not in readme


def test_python_badge_matches_supported_project_runtimes() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    versions = sorted(
        tuple(int(part) for part in classifier.rsplit(" :: ", 1)[1].split("."))
        for classifier in project["classifiers"]
        if classifier.startswith("Programming Language :: Python :: 3.")
    )
    oldest, newest = (".".join(str(part) for part in version) for version in (versions[0], versions[-1]))
    metadata = json.loads((ROOT / ".github/readme_badges.json").read_text(encoding="utf-8"))
    badge = next(badge for badge in metadata["badges"] if badge["alt"].startswith("Python "))
    assert badge["alt"] == f"Python {oldest}\N{EN DASH}{newest}"
    assert f"python-{oldest}%20%E2%80%93%20{newest}-" in badge["image"]
    assert project["requires-python"] == f">={oldest}"


def test_badge_writer_normalizes_crlf_without_changing_document_text(tmp_path: Path) -> None:
    metadata = tmp_path / badges.CANONICAL_METADATA_PATH
    metadata.parent.mkdir()
    metadata.write_bytes((ROOT / badges.CANONICAL_METADATA_PATH).read_bytes())
    text = "# Title\n\n" + badges.render_badge_block(badges.load_metadata(tmp_path)) + "\n\nUser content.\n"
    readme = tmp_path / badges.README_PATH
    original = text.replace("\n", "\r\n").encode("utf-8")
    readme.write_bytes(original)
    assert badges.update_readme(tmp_path, write=False) == 1
    assert readme.read_bytes() == original
    assert badges.update_readme(tmp_path, write=True) == 0
    assert readme.read_bytes() == text.encode("utf-8")
    assert badges.update_readme(tmp_path, write=False) == 0


@pytest.mark.parametrize(
    "text",
    [
        badges.BADGE_BLOCK_BEGIN,
        badges.BADGE_BLOCK_END + "\n" + badges.BADGE_BLOCK_BEGIN,
        badges.BADGE_BLOCK_BEGIN + "\n" + badges.BADGE_BLOCK_BEGIN + "\n" + badges.BADGE_BLOCK_END,
        badges.BADGE_BLOCK_BEGIN + "\n" + badges.BADGE_BLOCK_END + "\n" + badges.BADGE_BLOCK_END,
    ],
)
def test_badge_block_rejects_ambiguous_markers(text):
    with pytest.raises(RuntimeError):
        badges.extract_badge_block(text)


def test_badge_writer_leaves_reversed_marker_document_unchanged(tmp_path):
    metadata = tmp_path / badges.CANONICAL_METADATA_PATH
    metadata.parent.mkdir()
    metadata.write_bytes((ROOT / badges.CANONICAL_METADATA_PATH).read_bytes())
    readme = tmp_path / badges.README_PATH
    original = (badges.BADGE_BLOCK_END + "\nUser content.\n" + badges.BADGE_BLOCK_BEGIN + "\n").encode()
    readme.write_bytes(original)
    with pytest.raises(RuntimeError, match="reversed"):
        badges.update_readme(tmp_path, write=True)
    assert readme.read_bytes() == original


def test_legacy_branch_keeps_complete_remote_reference(monkeypatch, tmp_path):
    monkeypatch.setattr(badges, "_run_git", lambda *_args: "refs/remotes/origin/release/stable")
    assert badges._resolve_branch_name(tmp_path, "origin") == "release/stable"


def test_legacy_branch_fallback_uses_cached_remote_metadata(monkeypatch, tmp_path):
    observed = []

    def git(_root, *args):
        observed.append(args)
        if args[0] == "symbolic-ref":
            raise subprocess.CalledProcessError(1, args)
        if args[0] == "remote":
            return "HEAD branch: (not queried)"
        return "main"

    monkeypatch.setattr(badges, "_run_git", git)
    assert badges._resolve_branch_name(tmp_path, "origin") == "main"
    assert ("remote", "show", "-n", "origin") in observed


def test_legacy_git_reads_have_a_timeout(monkeypatch, tmp_path):
    def run(command, **kwargs):
        assert kwargs["timeout"] == 60
        return subprocess.CompletedProcess(command, 0, "main\n", "")

    monkeypatch.setattr(badges, "_git_executable", lambda: "git")
    monkeypatch.setattr(badges.subprocess, "run", run)
    assert badges._run_git(tmp_path, "rev-parse", "HEAD") == "main"


def test_badge_cli_reports_malformed_markers_without_writing(tmp_path, capsys):
    readme = tmp_path / badges.README_PATH
    original = (badges.BADGE_BLOCK_END + "\nUser content.\n" + badges.BADGE_BLOCK_BEGIN + "\n").encode()
    readme.write_bytes(original)
    assert badges.main(["--repo-root", str(tmp_path), "--write"]) == 1
    assert "generated badge markers are reversed" in capsys.readouterr().err
    assert readme.read_bytes() == original


@pytest.mark.parametrize("template", ["{unknown}", "{}", "{repo_path.missing}", "{"])
def test_badge_cli_reports_invalid_template_without_writing(tmp_path, capsys, template):
    metadata = tmp_path / badges.CANONICAL_METADATA_PATH
    metadata.parent.mkdir()
    value = json.loads((ROOT / badges.CANONICAL_METADATA_PATH).read_bytes())
    value["badges"][0]["image"] = template
    metadata.write_text(json.dumps(value), encoding="utf-8")
    readme = tmp_path / badges.README_PATH
    original = (badges.BADGE_BLOCK_BEGIN + "\nstale\n" + badges.BADGE_BLOCK_END + "\nUser content.\n").encode()
    readme.write_bytes(original)
    assert badges.main(["--repo-root", str(tmp_path), "--write"]) == 1
    assert "Invalid badge template" in capsys.readouterr().err
    assert readme.read_bytes() == original
