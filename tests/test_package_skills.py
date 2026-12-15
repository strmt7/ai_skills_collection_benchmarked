from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from io import BufferedReader
from pathlib import Path
from threading import Barrier
from typing import Any

import _package_library as library_layout
import package_skills
import pytest
import yaml

ENTRY: dict[str, Any] = {
    "id": "example-skill",
    "name": "Example skill",
    "description": "Check a portable output package.",
    "category": "Engineering",
    "subcategory": "Reference",
    "agent_ready_path": "included/agent-ready/by-category/engineering/reference/example-skill/SKILL.md",
    "install_name": "example-skill",
    "mirrored_path": "included/skills/by-category/engineering/reference/example-skill",
    "source_path": "skills/example/SKILL.md",
    "source_repo": "example/project",
    "commit_sha": "a" * 40,
    "selected_ref": "v1",
    "immutable_source_url": "https://github.com/example/project/blob/" + "a" * 40 + "/skills/example/SKILL.md",
    "skill_file_sha256": "b" * 64,
    "skill_dir_sha256": "c" * 64,
    "benchmark_scenarios": ["fixture"],
    "benchmark_status": "artifact_gated",
}


@pytest.fixture(scope="module")
def published_source_template(
    tmp_path_factory: pytest.TempPathFactory, package_git_environment: dict[str, str]
) -> Path:
    """Build the committed package fixture once per pytest worker."""
    temporary = tmp_path_factory.mktemp("package-source-template")
    root = temporary / "collection"
    root.mkdir()

    def git(*arguments: str) -> None:
        subprocess.run(
            [
                "git",
                "-c",
                "core.longpaths=true",
                "-c",
                "core.autocrlf=false",
                "-c",
                "commit.gpgsign=false",
                "-C",
                str(root),
                *arguments,
            ],
            check=True,
            capture_output=True,
            timeout=20,
            env=package_git_environment,
        )

    def place(name: str, data: bytes) -> None:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    git("init", "-q", "--initial-branch=main")
    git("config", "--local", "core.autocrlf", "true")
    git("config", "--local", "core.hooksPath", str(temporary / "no-hooks"))
    for name in (*package_skills.RUNTIME_PATHS, *package_skills.LINUX_COCOINDEX_PATHS):
        place(name, b"locked fixture\n")
    for name in library_layout.SEARCH_FILES:
        place(name, (package_skills.ROOT / name).read_bytes())
    place(
        ENTRY["mirrored_path"] + "/SKILL.md",
        b"---\nname: example-skill\ndescription: Check a portable output package.\n---\n",
    )
    place(ENTRY["mirrored_path"] + "/scripts/run.sh", b"#!/bin/sh\nexit 0\n")
    place(ENTRY["agent_ready_path"], package_skills.build_catalog.render_agent_ready_skill(ENTRY).encode())
    notice = "artifacts/source-notices/example/LICENSE"
    notice_bytes = b"Recorded upstream notice\n"
    place(notice, notice_bytes)
    place("data/skills_catalog.json", json.dumps([ENTRY]).encode())
    audit = {
        "skill_id": ENTRY["id"],
        **{
            key: ENTRY[key]
            for key in ("name", "category", "source_repo", "source_path", "mirrored_path", "agent_ready_path")
        },
        "risk_level": "likely_non_working",
        "blocking_count": 1,
        "warning_count": 0,
        "info_count": 0,
        "findings": [{"severity": "blocking", "detail": "Missing [guide](missing.md)\n# source text"}],
    }
    place("data/skill_risk_audit.json", json.dumps({"audit_version": 1, "skills": [audit]}).encode())

    place(
        "data/source_lock.json",
        json.dumps(
            {
                "sources": [
                    {
                        "repo": ENTRY["source_repo"],
                        "commit_sha": ENTRY["commit_sha"],
                        "selected_ref": ENTRY["selected_ref"],
                        "skills": [ENTRY],
                        "preserved_notice": {
                            "commit_sha": ENTRY["commit_sha"],
                            "path": notice,
                            "sha256": hashlib.sha256(notice_bytes).hexdigest(),
                        },
                    }
                ]
            },
        ).encode(),
    )
    git("add", "--all")
    git("update-index", "--chmod=+x", "--", ENTRY["mirrored_path"] + "/scripts/run.sh")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "package fixture")
    (root / ENTRY["mirrored_path"] / "SKILL.md").write_bytes(b"private draft\n")
    (root / ENTRY["agent_ready_path"]).write_bytes(b"private wrapper draft\n")
    (root / ENTRY["mirrored_path"] / "untracked.txt").write_text("local scratch", encoding="utf-8")
    return root


@pytest.fixture
def published_source(published_source_template: Path, tmp_path: Path, isolated_package_git: None) -> Path:
    """Give each package test an isolated copy of the committed fixture."""
    root = tmp_path / "collection"
    shutil.copytree(published_source_template, root)
    return root


def test_package_git_preserves_parent_configuration(request, package_git_environment):
    inherited = {key: value for key, value in os.environ.items() if key.upper().startswith("GIT_")}
    checkout = request.getfixturevalue("published_source")
    actual = {key: value for key, value in os.environ.items() if key.upper().startswith("GIT_")}
    assert actual.keys() == inherited.keys()
    assert all(actual[key] == inherited[key] for key in inherited)
    assert {key for key in package_git_environment if key.upper().startswith("GIT_")} == {
        "GIT_CONFIG_GLOBAL",
        "GIT_CONFIG_NOSYSTEM",
    }
    assert package_skills.git_bytes(checkout, "rev-parse", "--is-inside-work-tree") == b"true\n"


def test_published_package_fixture_copies_worktree_and_git_objects(
    published_source_template: Path, published_source: Path
) -> None:
    relative = ENTRY["mirrored_path"] + "/SKILL.md"
    template_head = package_skills.git_bytes(published_source_template, "rev-parse", "HEAD").rstrip()
    copied_head = package_skills.git_bytes(published_source, "rev-parse", "HEAD").rstrip()
    assert template_head == copied_head
    assert (published_source_template / relative).read_bytes() == (published_source / relative).read_bytes()
    (published_source / relative).write_bytes(b"new local draft\n")
    assert (published_source_template / relative).read_bytes() == b"private draft\n"
    object_file = Path(".git/objects") / template_head[:2].decode() / template_head[2:].decode()
    assert (published_source_template / object_file).read_bytes() == (published_source / object_file).read_bytes()
    assert not (published_source_template / object_file).samefile(published_source / object_file)


@pytest.mark.parametrize(
    ("path", "expected"),
    [("data/skills_catalog.json", "Expected one catalog entry"), ("data/source_lock.json", "Expected one source lock")],
)
def test_selected_rows_preserves_duplicate_diagnostics(published_source, monkeypatch, path, expected):
    git_bytes = package_skills.git_bytes

    def read(root, *arguments):
        data = git_bytes(root, *arguments)
        if arguments == ("show", f"HEAD:{path}"):
            record = json.loads(data)
            rows = record if isinstance(record, list) else record["sources"][0]["skills"]
            rows.append(rows[0])
            return json.dumps(record).encode()
        return data

    monkeypatch.setattr(package_skills, "git_bytes", read)
    with pytest.raises(ValueError, match=expected):
        package_skills.selected_rows(published_source, "HEAD", [ENTRY["id"]])


def test_snapshot_reads_separate_blobs_under_the_batch_budget(published_source, monkeypatch):
    revision = package_skills.git_bytes(published_source, "rev-parse", "HEAD").decode().strip()
    expected = list(package_skills.snapshot(published_source, revision, ENTRY["mirrored_path"]))
    assert [mode for _, mode, _, _ in expected] == ["100644", "100755"]
    calls: list[bytes] = []
    run = subprocess.run

    def record(command, **kwargs):
        if command[-2:] == ["cat-file", "--batch"]:
            calls.append(kwargs["input"])
        return run(command, **kwargs)

    monkeypatch.setattr(package_skills, "MAX_GIT_BATCH_BYTES", 1)
    monkeypatch.setattr(subprocess, "run", record)
    assert list(package_skills.snapshot(published_source, revision, ENTRY["mirrored_path"])) == expected
    assert calls == [(oid + "\n").encode("ascii") for _, _, oid, _ in expected]


@pytest.mark.parametrize(
    "defect", ["absent", "duplicate", "wrong-source", "missing-detail", "wrong-level", "wrong-count"]
)
def test_export_requires_matching_committed_audit(published_source, tmp_path, monkeypatch, defect):
    git_bytes = package_skills.git_bytes

    def read(root, *arguments):
        data = git_bytes(root, *arguments)
        if not arguments[-1].endswith(":data/skill_risk_audit.json"):
            return data
        audit = json.loads(data)
        [row] = audit["skills"]
        if defect == "absent":
            audit["skills"] = []
        elif defect == "duplicate":
            audit["skills"].append(row)
        elif defect == "wrong-source":
            row["source_path"] = "another/SKILL.md"
        elif defect == "missing-detail":
            row["findings"][0]["detail"] = ""
        elif defect == "wrong-level":
            row["risk_level"] = "no_static_risk_found"
        else:
            row["blocking_count"] = 0
        return json.dumps(audit).encode()

    monkeypatch.setattr(package_skills, "git_bytes", read)
    target = tmp_path / "misleading.zip"
    with pytest.raises(ValueError, match="mirror audit"):
        package_skills.export(published_source, [ENTRY["id"]], target)
    assert not target.exists()


def test_export_uses_lock_and_resolves_all_delivered_routes(
    published_source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    installed = dict(
        ENTRY, agent_ready_path=".agents/skills/example-skill/SKILL.md", mirrored_path="sources/example-skill"
    )
    expected = package_skills.build_catalog.render_agent_ready_skill(installed).encode()

    def reject_live_renderer(*args: Any, **kwargs: Any) -> None:
        pytest.fail("Export must use the committed wrapper")

    monkeypatch.setattr(package_skills.build_catalog, "render_agent_ready_skill", reject_live_renderer)
    (published_source / "data/skill_risk_audit.json").write_bytes(b"unpublished")
    first, second = tmp_path / "one.zip", tmp_path / "another path.zip"
    scratch = tmp_path / "detached workspace"
    report = package_skills.export(published_source, ["example-skill"], first)
    assert package_skills.export(published_source, ["example-skill"], second) == report
    assert first.read_bytes() == second.read_bytes()
    assert package_skills.verify(first) == report
    with zipfile.ZipFile(first) as package:
        manifest = json.loads(package.read("package-manifest.json"))
        [skill] = manifest["skills"]
        assert package.read(skill["entrypoint"]) == expected
        status = package.read("docs/benchmark-results.md").decode()
        assert "Static audit `likely_non_working`" in status
        assert b"{baseDir}" in package.read("README.md")
        assert "\n    [blocking] Missing [guide](missing.md) # source text" in status
        assert skill["source_entrypoint"] == "sources/example-skill/SKILL.md"
        assert package.read(skill["source_entrypoint"]).startswith(b"---\n")
        assert not any(name.endswith("untracked.txt") for name in package.namelist())
        assert package.read(skill["source_notice"]) == b"Recorded upstream notice\n"
        script = "sources/example-skill/scripts/run.sh"
        assert package.getinfo(script).external_attr >> 16 == 0o100755
        assert manifest["files"][script]["mode"] == "100755"
    assert package_skills.extract(first, scratch) == report
    assert (scratch / package_skills.MANIFEST).is_file()
    if os.name != "nt":
        assert stat.S_IMODE((scratch / script).stat().st_mode) == 0o755
        assert stat.S_IMODE((scratch / "README.md").stat().st_mode) == 0o644
    entry = scratch / skill["entrypoint"]
    text = entry.read_text(encoding="utf-8")
    header = yaml.safe_load(text.split("---\n", 2)[1])
    assert header["name"] == entry.parent.name
    assert (entry.parent / header["metadata"]["source_mirror"]).samefile(scratch / skill["source_entrypoint"])
    assert "../../../docs/agent-tools.md" in text and "../../../docs/benchmark-results.md" in text
    assert (scratch / "docs/agent-tools.md").is_file() and (scratch / "docs/benchmark-results.md").is_file()
    assert list((entry.parent).rglob("SKILL.md")) == [entry]


@pytest.mark.parametrize(
    ("route", "duplicate", "error"),
    [
        ("  source_mirror:", "  source_mirror: wrong-route\n", "header or title"),
        ("- Source mirror:", "- Source mirror: missing\n", "source route"),
        ("Before repository work", "[Mandatory agent tools](wrong-route)\n\n", "Mandatory agent tools link"),
        (
            "- [Static benchmark results]",
            "- [Static benchmark results](wrong-route)\n",
            "Static benchmark results link",
        ),
    ],
)
def test_rebase_rejects_ambiguous_wrapper_routes(route: str, duplicate: str, error: str) -> None:
    original = package_skills.build_catalog.render_agent_ready_skill(ENTRY)
    assert original.count(route) == 1
    damaged = original.replace(route, duplicate + route).encode()
    with pytest.raises(ValueError, match=error):
        package_skills._rebase_agent_ready(
            damaged, ENTRY, ".agents/skills/example-skill/SKILL.md", "sources/example-skill/SKILL.md"
        )


@pytest.mark.parametrize(
    ("defect", "error"),
    [
        ("missing-linux-tool", "Linux CocoIndex runtime differs"),
        ("missing-profile", "Linux CocoIndex runtime differs"),
        ("wrong-linux-blob", "Git blob checksum differs"),
    ],
)
def test_linux_export_requires_complete_revision_bound_runtime(
    published_source: Path, tmp_path: Path, defect: str, error: str
) -> None:
    clean, changed = tmp_path / "linux.zip", tmp_path / "changed.zip"
    report = package_skills.export(published_source, ["example-skill"], clean, linux_cocoindex=True)
    assert report["linux_cocoindex"] is True
    assert package_skills.verify(clean) == report
    tool = "tools/cocoindex_linux_search.py"
    with zipfile.ZipFile(clean) as original, zipfile.ZipFile(changed, "x") as replacement:
        manifest = json.loads(original.read(package_skills.MANIFEST))
        assert manifest["linux_cocoindex"] is True
        assert set(package_skills.LINUX_COCOINDEX_PATHS) <= manifest["files"].keys()
        assert b"python3 tools/setup_cocoindex_linux.py setup" in original.read("README.md")
        if defect == "missing-linux-tool":
            del manifest["files"][tool]
        elif defect == "missing-profile":
            del manifest["linux_cocoindex"]
        else:
            manifest["files"][tool]["git_blob"] = "0" * 40
        for item in original.infolist():
            if item.filename != package_skills.MANIFEST and item.filename in manifest["files"]:
                replacement.writestr(item, original.read(item))
        package_skills.put(replacement, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")
    with pytest.raises(ValueError, match=error):
        package_skills.verify(changed)


@pytest.mark.parametrize("defect", ["bad-digest", "missing-runtime"])
def test_verify_requires_exact_contents_and_runtime(published_source: Path, tmp_path: Path, defect: str) -> None:
    clean, changed = tmp_path / "clean.zip", tmp_path / "changed.zip"
    package_skills.export(published_source, ["example-skill"], clean)
    with zipfile.ZipFile(clean) as original, zipfile.ZipFile(changed, "x") as replacement:
        metadata: dict[str, Any] = json.loads(original.read(package_skills.MANIFEST))
        removed = "toolchains/bootstrap/NativeSupervisor.dll" if defect == "missing-runtime" else None
        if removed:
            del metadata["files"][removed]
        for item in original.infolist():
            if item.filename == removed:
                continue
            data = original.read(item)
            if item.filename == package_skills.MANIFEST:
                data = json.dumps(metadata).encode()
            elif defect == "bad-digest" and item.filename == "docs/agent-tools.md":
                data = b"x" + data[1:]
            replacement.writestr(item, data)
    error = "required runtime" if removed else "file digest differs"
    with pytest.raises(ValueError, match=error):
        package_skills.verify(changed)
    destination = tmp_path / "installation"
    with pytest.raises(ValueError, match=error):
        package_skills.extract(changed, destination)
    assert not destination.exists() and not list(tmp_path.glob(".skill-install-*"))


@pytest.mark.parametrize("operation", ["verify", "extract"])
def test_package_cli_reports_unsupported_zip_version(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], operation: str
) -> None:
    package = tmp_path / "newer-format.zip"
    with zipfile.ZipFile(package, "x") as archive:
        member = zipfile.ZipInfo("ordinary.txt")
        member.extract_version = 99
        archive.writestr(member, b"Plain text\n")
    destination = tmp_path / "installation"
    arguments = [operation, str(package)]
    if operation == "extract":
        arguments.extend(("--destination", str(destination)))
    assert package_skills.main(arguments) == 1
    streams = capsys.readouterr()
    assert streams.out == ""
    assert streams.err.startswith("Package error: ")
    assert "zip file version" in streams.err
    assert not destination.exists() and not list(tmp_path.glob(".skill-install-*"))


@pytest.mark.parametrize("operation", ["export", "extract"])
@pytest.mark.parametrize("parent_is_file", [False, True])
def test_package_cli_reports_the_requested_output_parent(
    published_source: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    operation: str,
    parent_is_file: bool,
) -> None:
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    parent = tmp_path / "requested-parent"
    if parent_is_file:
        parent.write_bytes(b"Existing file\n")
    args = (
        [operation, "--skill", "unused", "--output", str(parent / "export.zip")]
        if operation == "export"
        else [operation, str(tmp_path / "existing.zip"), "--destination", str(parent / "install")]
    )

    assert package_skills.main(args) == 1

    output = capsys.readouterr()
    assert output.out == ""
    assert "Package output requires an existing parent directory" in output.err
    assert output.err.endswith(f": {os.fspath(parent)!r}\n")
    assert ".skill-" not in output.err
    if parent_is_file:
        assert parent.read_bytes() == b"Existing file\n"
    else:
        assert not parent.exists()


@pytest.mark.parametrize("revision_input", ["HEAD", "abbreviated"])
def test_assembly_resolves_the_revision_before_recording_it(
    published_source: Path, tmp_path: Path, revision_input: str
) -> None:
    exported = tmp_path / "exported.zip"
    expected = package_skills.export(published_source, [ENTRY["id"]], exported)
    assembled = tmp_path / "assembled.zip"
    revision = expected["collection_commit"][:12] if revision_input == "abbreviated" else revision_input

    package_skills.assemble(published_source, revision, [ENTRY["id"]], assembled)

    assert package_skills.verify(assembled) == expected
    assert assembled.read_bytes() == exported.read_bytes()


def test_assembly_and_verification_use_the_same_manifest_byte_budget(
    published_source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = tmp_path / "original.zip"
    report = package_skills.export(published_source, ["example-skill"], original)
    with zipfile.ZipFile(original) as archive:
        total = sum(member.file_size for member in archive.infolist())

    exact = tmp_path / "exact.zip"
    monkeypatch.setattr(package_skills, "MAX_BYTES", total)
    package_skills.assemble(published_source, report["collection_commit"], ["example-skill"], exact)
    assert package_skills.verify(exact) == report

    monkeypatch.setattr(package_skills, "MAX_BYTES", total - 1)
    with pytest.raises(ValueError, match="resource budget"):
        package_skills.assemble(
            published_source, report["collection_commit"], ["example-skill"], tmp_path / "staged.zip"
        )
    with pytest.raises(ValueError, match="resource budget"):
        package_skills.verify(exact)


@pytest.mark.parametrize(
    ("defect", "error"),
    [
        ("extra-entrypoint", "skill discovery inventory"),
        ("duplicate-route", "inconsistent source or entrypoint"),
        ("wrong-git-blob", "Git blob checksum differs"),
    ],
)
def test_verify_rejects_inconsistent_delivery_metadata(
    published_source: Path, tmp_path: Path, defect: str, error: str
) -> None:
    clean, changed = tmp_path / "clean.zip", tmp_path / "changed.zip"
    package_skills.export(published_source, ["example-skill"], clean)
    with zipfile.ZipFile(clean) as original, zipfile.ZipFile(changed, "x") as replacement:
        manifest = json.loads(original.read(package_skills.MANIFEST))
        for item in original.infolist():
            if item.filename != package_skills.MANIFEST:
                replacement.writestr(item, original.read(item))

        if defect == "extra-entrypoint":
            path = ".agents/skills/unlisted/SKILL.md"
            data = b"# Unlisted fixture\n"
            manifest["files"][path] = {"mode": "100644", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            package_skills.put(replacement, path, data, "100644")
        elif defect == "duplicate-route":
            manifest["skills"].append(dict(manifest["skills"][0], id="another-skill"))
        else:
            source = manifest["skills"][0]["source_entrypoint"]
            manifest["files"][source]["git_blob"] = "0" * 40
        package_skills.put(replacement, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")

    with pytest.raises(ValueError, match=error):
        package_skills.verify(changed)


@pytest.mark.parametrize(
    ("defect", "error"),
    [
        ("missing-manifest", "Package manifest is missing"),
        ("skill-record", "A packaged skill must be a JSON object"),
        ("source-notice", "inconsistent source or entrypoint"),
        ("file-record", "Package file metadata must be a JSON object"),
        ("noninteger-size", "Package file metadata differs"),
        ("boolean-size", "Package file metadata differs"),
    ],
)
def test_malformed_manifest_fails_verification_and_extraction(
    published_source: Path, tmp_path: Path, defect: str, error: str
) -> None:
    clean, changed = tmp_path / "clean.zip", tmp_path / "changed.zip"
    package_skills.export(published_source, ["example-skill"], clean)
    with zipfile.ZipFile(clean) as original, zipfile.ZipFile(changed, "x") as replacement:
        manifest = json.loads(original.read(package_skills.MANIFEST))
        for item in original.infolist():
            if item.filename != package_skills.MANIFEST:
                replacement.writestr(item, original.read(item))

        filename = "docs/agent-tools.md"
        if defect == "skill-record":
            manifest["skills"][0] = None
        elif defect == "source-notice":
            manifest["skills"][0]["source_notice"] = []
        elif defect == "file-record":
            manifest["files"][filename] = None
        elif defect == "noninteger-size":
            row = manifest["files"][filename]
            row["bytes"] = float(row["bytes"])
        elif defect == "boolean-size":
            manifest["files"]["empty.txt"] = {
                "mode": "100644",
                "bytes": False,
                "sha256": hashlib.sha256(b"").hexdigest(),
            }
            package_skills.put(replacement, "empty.txt", b"", "100644")
        if defect != "missing-manifest":
            package_skills.put(replacement, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")

    with pytest.raises(ValueError, match=error):
        package_skills.verify(changed)
    destination = tmp_path / "installation"
    with pytest.raises(ValueError, match=error):
        package_skills.extract(changed, destination)
    assert not destination.exists() and not list(tmp_path.glob(".skill-install-*"))


def test_failed_export_leaves_existing_user_files_untouched(published_source: Path, tmp_path: Path) -> None:
    missing = tmp_path / "missing.zip"
    with pytest.raises(ValueError, match="catalog entry"):
        package_skills.export(published_source, ["unknown"], missing)
    assert not missing.exists() and not list(tmp_path.glob(".skill-package-*"))
    existing = tmp_path / "original.zip"
    existing.write_bytes(b"user content")
    with pytest.raises(ValueError, match="new .zip"):
        package_skills.export(published_source, ["example-skill"], existing)
    assert existing.read_bytes() == b"user content"


@pytest.mark.parametrize("extract", [False, True])
def test_archive_writes_during_verification_invalidate_the_result(
    published_source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extract: bool
) -> None:
    package = tmp_path / "portable.zip"
    destination = tmp_path / "installed"
    package_skills.export(published_source, [ENTRY["id"]], package)
    original_size = package.stat().st_size
    file_digest = package_skills.hashlib.file_digest

    def digest_after_append(stream: BufferedReader, algorithm: str) -> Any:
        with package.open("ab") as pending:
            pending.write(b"A concurrently appended trailer")
        return file_digest(stream, algorithm)

    monkeypatch.setattr(package_skills.hashlib, "file_digest", digest_after_append)
    with pytest.raises(ValueError, match="Package changed during verification"):
        if extract:
            package_skills.extract(package, destination)
        else:
            package_skills.verify(package)
    assert package.stat().st_size > original_size
    assert not destination.exists() and not list(tmp_path.glob(".skill-install-*"))


def test_extract_does_not_replace_an_existing_installation(published_source: Path, tmp_path: Path) -> None:
    path = tmp_path / "skills.zip"
    destination = tmp_path / "installation"
    package_skills.export(published_source, ["example-skill"], path)
    destination.mkdir()
    marker = destination / "local.txt"
    marker.write_bytes(b"user content")
    with pytest.raises(ValueError, match="new installation directory"):
        package_skills.extract(path, destination)
    assert set(destination.iterdir()) == {marker}
    assert marker.read_bytes() == b"user content"


@pytest.mark.skipif(os.name == "nt", reason="POSIX extraction reserves an empty destination directory")
def test_failed_install_keeps_rename_and_cleanup_errors(published_source, tmp_path, monkeypatch, capsys):
    package = tmp_path / "skills.zip"
    destination = tmp_path / "installation"
    package_skills.export(published_source, ["example-skill"], package)
    replace = Path.replace

    def fail(path, target):
        if target == destination:
            (destination / "user-file.txt").write_bytes(b"keep concurrent user output")
            raise PermissionError("fixture installation rename failed")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", fail)
    assert package_skills.main(["extract", str(package), "--destination", str(destination)]) == 1
    error = capsys.readouterr().err
    assert "fixture installation rename failed" in error
    assert "Cleanup of the installation reservation" in error
    assert (destination / "user-file.txt").read_bytes() == b"keep concurrent user output"
    assert not list(tmp_path.glob(".skill-install-*"))


def test_concurrent_extract_publishes_one_installation(
    published_source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = tmp_path / "skills.zip"
    destination = tmp_path / "installation"
    expected = package_skills.export(published_source, ["example-skill"], package)
    prepared = Barrier(2, timeout=10)
    verify_package = package_skills._verify_package

    def wait_for_both_extractions(path: Path, staging: Path | None = None) -> dict[str, Any]:
        result = verify_package(path, staging)
        prepared.wait()
        return result

    def extract() -> dict[str, Any] | None:
        try:
            return package_skills.extract(package, destination)
        except FileExistsError:
            return None

    monkeypatch.setattr(package_skills, "_verify_package", wait_for_both_extractions)
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(extract)
        second = executor.submit(extract)
        results = [first.result(), second.result()]
    assert results.count(expected) == 1 and results.count(None) == 1
    assert (destination / package_skills.MANIFEST).is_file()
    assert not list(tmp_path.glob(".skill-install-*"))


@pytest.mark.parametrize(
    "paths",
    [
        ("Readme", "README"),
        ("Tools/a", "tools/b"),
        ("a", "A/b"),
        ("café.md", "cafe\u0301.md"),
        ("café/a", "cafe\u0301/b"),
        ("café", "cafe\u0301/a"),
    ],
)
def test_installed_names_preserve_portable_path_identity(paths: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="paths collide|paths overlap"):
        package_skills.portable_inventory(paths)


def test_portable_inventory_keeps_each_original_unicode_spelling() -> None:
    paths = {"docs/café.md", "docs/e\u0301lan.md"}
    assert package_skills.portable_inventory(paths) == paths


OVERLAY = "included/improved/skills/example-maintained"
ORIGINAL = f"{OVERLAY}/provenance/original-SKILL.md"
OVERLAY_SCRIPT = f"{OVERLAY}/scripts/run.sh"


def _commit_fixture_paths(root: Path, paths: list[str], executable: str | None = None) -> None:
    commands = [["add", "--", *paths]]
    if executable is not None:
        commands.append(["update-index", "--chmod=+x", "--", executable])
    commands.append(["commit", "-qm", "maintained package fixture"])
    for arguments in commands:
        subprocess.run(
            [
                "git",
                "-c",
                "core.autocrlf=false",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "-C",
                str(root),
                *arguments,
            ],
            check=True,
            capture_output=True,
            timeout=20,
        )


def test_export_routes_placeholders_to_the_original_directory(published_source, tmp_path):
    mirror = ENTRY["mirrored_path"]
    source = (
        b"[existing]({baseDir}/references/example.md) [again]({baseDir}/references/example.md)\n"
        b"[missing]({baseDir}/references/only-in-draft.md) [escape]({baseDir}/../../README.md)\n"
        b"[script]({baseDir}/scripts/run.sh) [external](https://example.org/ref.md)\n"
    )
    folder = published_source / mirror / "references"
    folder.mkdir()
    (folder / "example.md").write_bytes(b"packaged reference\n")
    (published_source / mirror / "SKILL.md").write_bytes(source)
    _commit_fixture_paths(published_source, [mirror + "/SKILL.md", mirror + "/references/example.md"])
    (folder / "only-in-draft.md").write_bytes(b"uncommitted")
    (folder / "example.md").unlink()
    package, installation = tmp_path / "example.zip", tmp_path / "relocated installation"
    package_skills.export(published_source, [ENTRY["id"]], package)
    package_skills.extract(package, installation)
    wrapper = installation / ".agents/skills/example-skill/SKILL.md"
    root = installation / "sources/example-skill"
    assert (root / "SKILL.md").read_bytes() == source
    relative = "../../../sources/example-skill"
    assert f"`{relative}` relative to this file" in wrapper.read_text(encoding="utf-8")
    assert (wrapper.parent / relative).samefile(root)
    report = installation / "docs/benchmark-results.md"
    links = [line for line in report.read_text(encoding="utf-8").splitlines() if line.startswith("- [`")]
    assert "- File `sources/example-skill/scripts/run.sh`" in report.read_text(encoding="utf-8")
    assert links == ["- [`references/example.md`](../sources/example-skill/references/example.md)"]
    assert (report.parent / links[0].split("](")[1][:-1]).read_bytes() == b"packaged reference\n"


def test_ordered_snapshot_round_trips_git_order_and_rejects_ambiguous_paths(published_source):
    mirror, wrapper = ENTRY["mirrored_path"], ENTRY["agent_ready_path"]
    snapshot = package_skills.snapshot
    expected = [*snapshot(published_source, "HEAD", mirror), *snapshot(published_source, "HEAD", wrapper)]
    assert list(snapshot(published_source, "HEAD", mirror, wrapper, ordered=True)) == expected
    for extra, error in ((mirror, "Duplicate"), (mirror + "/scripts", "Overlapping"), ("absent", "missing")):
        with pytest.raises(ValueError, match=error):
            list(snapshot(published_source, "HEAD", mirror, extra, ordered=True))


def test_mirror_stream_limits_command_size_without_reordering(published_source, monkeypatch):
    entries: list[tuple[dict[str, Any], dict[str, Any]]] = []
    changes = []
    for alias in ("z-last", "a-first"):
        entry = dict(ENTRY, id=alias, install_name=alias)
        for key in ("mirrored_path", "agent_ready_path"):
            entry[key] = ENTRY[key].replace("example-skill", alias)
            path = entry[key] + ("/SKILL.md" if key == "mirrored_path" else "")
            target = published_source / path
            target.parent.mkdir(parents=True)
            target.write_bytes(f"{alias} {key}".encode())
            changes.append(path)
        entries.append((entry, {}))
    _commit_fixture_paths(published_source, changes)
    calls = []
    original = package_skills.git_bytes

    def observe(root, *args):
        if "ls-tree" in args:
            calls.append(args[args.index("--") + 1 :])
        return original(root, *args)

    monkeypatch.setattr(package_skills, "git_bytes", observe)
    combined = list(package_skills._mirror_stream(published_source, "HEAD", entries))
    assert [row[0] for row in combined] == changes
    assert len(calls) == 1
    limit = max(sum(len(path.encode()) + 3 for path in pair) for pair in (calls[0][:2], calls[0][2:]))
    calls.clear()
    monkeypatch.setattr(package_skills, "MAX_GIT_PATH_BYTES", limit)
    assert list(package_skills._mirror_stream(published_source, "HEAD", entries)) == combined
    assert len(calls) == 2
    monkeypatch.setattr(package_skills, "MAX_GIT_PATH_BYTES", 1)
    with pytest.raises(ValueError, match="argument budget"):
        list(package_skills._mirror_stream(published_source, "HEAD", entries))


def test_export_checks_git_framing_after_the_last_wrapper(published_source, tmp_path, monkeypatch):
    run = subprocess.run
    wrapper = package_skills.git_bytes(published_source, "rev-parse", "HEAD:" + ENTRY["agent_ready_path"]).strip()

    def corrupt(command, **kwargs):
        result = run(command, **kwargs)
        if command[-2:] == ["cat-file", "--batch"] and wrapper in kwargs["input"].splitlines():
            result.stdout += b"unexpected"
        return result

    monkeypatch.setattr(subprocess, "run", corrupt)
    package = tmp_path / "broken.zip"
    with pytest.raises(ValueError, match="unexpected package object bytes"):
        package_skills.export(published_source, [ENTRY["id"]], package)
    assert not package.exists()


def _maintained_fixture(root: Path, historical: bool = False, upstream: str | None = None) -> dict[str, Any]:
    git = package_skills.git_bytes
    digest = package_skills.build_catalog.sha256_normalized_bytes
    current_source = git(root, "show", f"HEAD:{ENTRY['mirrored_path']}/SKILL.md")
    current_repo = upstream if upstream and not historical else ENTRY["source_repo"]
    current_url = f"https://github.com/{current_repo}/blob/{ENTRY['commit_sha']}/{ENTRY['source_path']}"
    current_entry = dict(ENTRY, skill_file_sha256=digest(current_source), immutable_source_url=current_url)
    original = current_source.replace(b"\n", b"\r\n")
    source = current_entry
    payloads = {
        f"{OVERLAY}/SKILL.md": (
            b"---\nname: example-maintained\ndescription: Check maintained instructions.\nlicense: MIT\n"
            b"compatibility: Fixture Python runtime\n---\n"
            b"\nFollow [the fixture](scripts/run.sh).\n"
        ),
        f"{OVERLAY}/LICENSE": b"Fixture license notice\n",
        OVERLAY_SCRIPT: b"#!/bin/sh\nexit 0\n",
        ".gitattributes": f"{ORIGINAL} -text\n".encode(),
        "data/skills_catalog.json": package_skills.json_bytes([current_entry]),
    }
    if historical:
        original += b"Historical version.\r\n"
        revision = "d" * 40
        url = f"https://github.com/{upstream or ENTRY['source_repo']}/blob/{revision}/{ENTRY['source_path']}"
        source = dict(current_entry, commit_sha=revision, immutable_source_url=url, skill_file_sha256=digest(original))
        snapshot = "artifacts/source-history/fixture/original-SKILL.md"
        payloads[snapshot] = original
        payloads[package_skills.HISTORY_PATH] = package_skills.json_bytes(
            {
                "schema_version": 1,
                "versions": [
                    {
                        "entry": source,
                        "observed_catalog_revision": git(root, "rev-parse", "HEAD").decode().strip(),
                        "observed_catalog_sha256": hashlib.sha256(
                            git(root, "show", "HEAD:data/skills_catalog.json")
                        ).hexdigest(),
                        "skill_snapshot": snapshot,
                        "skill_snapshot_sha256": hashlib.sha256(original).hexdigest(),
                    }
                ],
            }
        )
    payloads[ORIGINAL] = original
    lock = json.loads(git(root, "show", "HEAD:data/source_lock.json"))
    lock["sources"][0]["skills"] = [current_entry]
    lock["sources"][0]["origin_url"] = f"https://github.com/{current_repo}.git"
    payloads["data/source_lock.json"] = package_skills.json_bytes(lock)
    declared = {
        name.removeprefix(OVERLAY + "/"): digest(data)
        for name, data in payloads.items()
        if name.startswith(OVERLAY + "/")
    }
    item = {
        "skill_id": ENTRY["id"],
        "source_commit": source["commit_sha"],
        "source_url": source["immutable_source_url"],
        "source_file_sha256": source["skill_file_sha256"],
        "overlay_path": OVERLAY,
        "overlay_sha256": declared["SKILL.md"],
        "original_path": ORIGINAL,
        "license": "MIT",
        "license_file_sha256": declared["LICENSE"],
        "performance_status": "unbenchmarked",
        "package_file_sha256": declared,
    }
    payloads[package_skills.OVERLAY_MANIFEST] = package_skills.json_bytes({"manifest_version": 1, "skills": [item]})
    for name, data in payloads.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    _commit_fixture_paths(root, list(payloads), OVERLAY_SCRIPT)
    return item


@pytest.mark.parametrize(
    ("historical", "upstream"), [(False, None), (True, None), (False, "example/renamed"), (True, "archive/example")]
)
def test_maintained_export_preserves_original_source_and_relational_routes(
    published_source: Path, tmp_path: Path, historical: bool, upstream: str | None
) -> None:
    item = _maintained_fixture(published_source, historical, upstream)
    original = (published_source / ORIGINAL).read_bytes()
    (published_source / ORIGINAL).write_bytes(b"private working copy\n")
    (published_source / OVERLAY / "untracked.txt").write_bytes(b"local scratch\n")
    output, repeat = tmp_path / "maintained.zip", tmp_path / "repeat.zip"
    package = package_skills.export(
        published_source, [ENTRY["id"]], output, maintained=True, linux_cocoindex=historical
    )
    assert package["variant"] == "maintained"
    assert package.get("linux_cocoindex", False) is historical
    assert (
        package_skills.export(published_source, [ENTRY["id"]], repeat, maintained=True, linux_cocoindex=historical)
        == package
    )
    assert output.read_bytes() == repeat.read_bytes()
    destination = tmp_path / "Relocated técnico"
    assert package_skills.extract(output, destination) == package
    manifest = json.loads((destination / package_skills.MANIFEST).read_bytes())
    [skill] = manifest["skills"]
    assert manifest["schema_version"] == 2 and manifest["variant"] == "maintained"
    assert skill["commit_sha"] == item["source_commit"]
    assert skill["immutable_source_url"] == item["source_url"]
    assert skill["source_repo"] == ENTRY["source_repo"]
    assert skill.get("upstream_repo") == upstream
    assert skill["performance_status"] == "unbenchmarked"
    assert (destination / skill["source_entrypoint"]).read_bytes() == original
    assert (destination / skill["source_notice"]).read_bytes() == b"Fixture license notice\n"
    assert "\r\n" in original.decode("utf-8")
    entry = destination / skill["entrypoint"]
    modified = destination / skill["maintained_entrypoint"]
    header, _ = package_skills.parse(entry.read_text(encoding="utf-8"))
    assert header["description"] == "Check maintained instructions."
    assert header["license"] == "MIT" and header["compatibility"] == "Fixture Python runtime"
    assert (entry.parent / f"../../../{OVERLAY}/SKILL.md").samefile(modified)
    assert "[the fixture](scripts/run.sh)" in modified.read_text(encoding="utf-8")
    assert manifest["files"][OVERLAY_SCRIPT]["mode"] == "100755"
    if os.name != "nt":
        assert stat.S_IMODE((destination / OVERLAY_SCRIPT).stat().st_mode) == 0o755
    assert not (destination / OVERLAY / "untracked.txt").exists()


def test_maintained_export_binds_the_renamed_repository_to_the_committed_lock(
    published_source: Path, tmp_path: Path
) -> None:
    _maintained_fixture(published_source, upstream="example/renamed")
    path = published_source / "data/source_lock.json"
    lock = json.loads(path.read_bytes())
    lock["sources"][0]["origin_url"] = "https://github.com/example/unrelated.git"
    path.write_bytes(package_skills.json_bytes(lock))
    _commit_fixture_paths(published_source, ["data/source_lock.json"])
    output = tmp_path / "wrong-origin.zip"
    with pytest.raises(ValueError, match="source URL differs from its pinned repository or file"):
        package_skills.export(published_source, [ENTRY["id"]], output, maintained=True)
    assert not output.exists() and not list(tmp_path.glob(".skill-package-*"))


def test_maintained_export_requires_exact_committed_overlay(published_source: Path, tmp_path: Path) -> None:
    item = _maintained_fixture(published_source)
    output = tmp_path / "unqualified.zip"
    file = published_source / OVERLAY_SCRIPT
    file.write_bytes(b"#!/bin/sh\nexit 3\n")
    _commit_fixture_paths(published_source, [OVERLAY_SCRIPT], OVERLAY_SCRIPT)
    with pytest.raises(ValueError, match="committed package bytes differ"):
        package_skills.export(published_source, [ENTRY["id"]], output, maintained=True)
    assert not output.exists()
    manifest = published_source / package_skills.OVERLAY_MANIFEST
    item["license_file_sha256"] = "0" * 64
    manifest.write_bytes(package_skills.json_bytes({"manifest_version": 1, "skills": [item]}))
    _commit_fixture_paths(published_source, [package_skills.OVERLAY_MANIFEST])
    with pytest.raises(ValueError, match="provenance or license"):
        package_skills.export(published_source, [ENTRY["id"]], output, maintained=True)
    assert not output.exists() and not list(tmp_path.glob(".skill-package-*"))


@pytest.mark.parametrize("defect", ["missing-original", "missing-blob", "wrong-upstream"])
def test_verify_rejects_an_incomplete_maintained_package(published_source: Path, tmp_path: Path, defect: str) -> None:
    _maintained_fixture(published_source)
    original, changed = tmp_path / "maintained.zip", tmp_path / "changed.zip"
    package_skills.export(published_source, [ENTRY["id"]], original, maintained=True)
    with zipfile.ZipFile(original) as clean, zipfile.ZipFile(changed, "x") as altered:
        manifest = json.loads(clean.read(package_skills.MANIFEST))
        if defect == "missing-original":
            del manifest["files"][ORIGINAL]
        elif defect == "missing-blob":
            del manifest["files"][OVERLAY_SCRIPT]["git_blob"]
        else:
            manifest["skills"][0]["upstream_repo"] = "example/unrelated"
        for item in clean.infolist():
            if item.filename in manifest["files"]:
                altered.writestr(item, clean.read(item))
        package_skills.put(altered, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")
    error = "Git blob identity is missing" if defect == "missing-blob" else "maintained routes"
    with pytest.raises(ValueError, match=error):
        package_skills.extract(changed, tmp_path / "partial")
    assert not (tmp_path / "partial").exists()


@pytest.mark.parametrize("maintained", [False, True])
def test_library_cli_installs_a_single_router(published_source, tmp_path, monkeypatch, capsys, maintained):
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    selection = ["--skill", ENTRY["id"]]
    if maintained:
        _maintained_fixture(published_source)
        selection.append("--maintained")
    output = tmp_path / "library.zip"
    assert (
        package_skills.main(["export", "--library", "--output", str(output), *(selection if maintained else [])]) == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert report["library"] and report["skills"] == 1
    assert report["variant"] == ("maintained" if maintained else "original")
    assert (
        package_skills.export(
            published_source, [ENTRY["id"]], tmp_path / "selected.zip", library=True, maintained=maintained
        )
        == report
    )
    install = tmp_path / "Moved library Ω"
    assert package_skills.extract(output, install) == report
    found = {f.parent.name for f in (install / ".agents/skills").glob("*/SKILL.md")}
    assert found == {"skill-library", *package_skills.TOOL_SKILLS}
    manifest = json.loads((install / package_skills.MANIFEST).read_bytes())
    assert manifest["schema_version"] == 3
    assert manifest["routing_version"] == 3
    [skill] = manifest["skills"]
    alias = "example-maintained" if maintained else "example-skill"
    assert skill["entrypoint"] == f"library/skills/{alias}/SKILL.md"
    wrapper = install / skill["entrypoint"]
    assert wrapper.is_file()
    assert (wrapper.parent / "../../../docs/agent-tools.md").samefile(install / "docs/agent-tools.md")
    target = skill["maintained_entrypoint" if maintained else "source_entrypoint"]
    assert "../../../" + target in wrapper.read_text(encoding="utf-8")
    assert (install / target).is_file()
    for path in ("README.md", "AGENTS.md", library_layout.ROUTER):
        assert "library/index.md" in (install / path).read_text(encoding="utf-8")
    assert "(pages/0001.md)" in (install / "library/index.md").read_text(encoding="utf-8")
    page = (install / "library/pages/0001.md").read_text(encoding="utf-8")
    assert f"(../skills/{alias}/SKILL.md)" in page
    assert ("Check maintained instructions." if maintained else ENTRY["description"]) in page

    command = [sys.executable, "-I", "-B", str(install / "library/find")]
    for args in (["--id", skill["id"]], ["--task", "maintained" if maintained else "portable"]):
        result = subprocess.run([*command, *args], cwd=tmp_path, check=True, capture_output=True, timeout=15)
        assert json.loads(result.stdout) == {
            "matches": [{"entrypoint": skill["entrypoint"], "preview": skill["preview"]}],
            "more": False,
        }
    assert not list(install.rglob("__pycache__"))
    (install / target).write_bytes(b"modified")
    result = subprocess.run([*command, "--task", "modified"], cwd=tmp_path, capture_output=True, timeout=15)
    assert result.returncode == 2 and b"digest mismatch" in result.stderr and not result.stdout


def test_library_selection_does_not_expand_empty_filters(published_source, tmp_path, monkeypatch):
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    output = tmp_path / "unwanted.zip"
    for extra in ([], ["--library", "--maintained"]):
        with pytest.raises(SystemExit) as exc:
            package_skills.main(["export", "--output", str(output), *extra])
        assert exc.value.code == 2
    for ids, library, maintained in (([], True, False), (None, False, False), (None, True, True)):
        with pytest.raises(ValueError, match="Select at least one"):
            package_skills.export(published_source, ids, output, library=library, maintained=maintained)
    with pytest.raises(ValueError, match="catalog"):
        package_skills.export(published_source, ["unknown"], output, library=True)
    assert not output.exists()


def test_directory_sorts_splits_and_quotes_descriptions():
    preview = library_layout.summary("alpha\n` [link](address) \u202e" + "z" * 200)
    assert len(preview) == 144 and preview.endswith("…")
    assert preview.startswith("alpha [link](address) z")
    rows = [
        dict(entrypoint=f"library/skills/task-{i:02}/SKILL.md", category="Tools", preview=preview)
        for i in range(library_layout.PAGE_SIZE + 1)
    ]
    rows.append(dict(rows[0], category="A & B", entrypoint="library/skills/first/SKILL.md"))
    rendered = library_layout.directory(rows[::-1])
    assert rendered == library_layout.directory(rows)
    assert rendered["library/index.md"].count(b"(pages/") == 3
    assert b"[first]" in rendered["library/pages/0001.md"]
    assert rendered["library/pages/0002.md"].count(b"(../skills/") == library_layout.PAGE_SIZE
    assert rendered["library/pages/0003.md"].count(b"(../skills/") == 1
    assert f"`{preview}`".encode() in rendered["library/pages/0003.md"]
    for field, value in (("category", "# Bad"), ("preview", "`"), ("preview", "x" * 145), ("preview", None)):
        with pytest.raises(ValueError, match="category or preview"):
            library_layout.directory([{**rows[0], field: value}])


@pytest.mark.parametrize("version", [1, 2])
def test_library_verifies_and_extracts_older_layouts(published_source, tmp_path, version):
    current = tmp_path / "current.zip"
    legacy = tmp_path / "legacy.zip"
    package_skills.export(published_source, None, current, library=True)
    with zipfile.ZipFile(current) as source, zipfile.ZipFile(legacy, "x") as archive:
        manifest = json.loads(source.read(package_skills.MANIFEST))
        if version == 1:
            del manifest["routing_version"]
        else:
            manifest["routing_version"] = version
        for path, _ in library_layout.SEARCH_FILES.values():
            del manifest["files"][path]
        for item in manifest["skills"]:
            del item["search_name"], item["search_description"]
        original = library_layout.directory(manifest["skills"], version=version)
        for name, metadata in manifest["files"].items():
            data = original[name] if name in original else source.read(name)
            metadata.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            package_skills.put(archive, name, data, metadata["mode"])
        package_skills.put(archive, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")
    install = tmp_path / "legacy"
    assert package_skills.verify(legacy) == package_skills.extract(legacy, install)
    assert (install / "library/index.md").read_bytes() == original["library/index.md"]


def test_library_rejects_rehashed_routing_changes(published_source, tmp_path):
    output = tmp_path / "valid.zip"
    package_skills.export(published_source, None, output, library=True)
    with zipfile.ZipFile(output) as source:
        for index, (path, error) in enumerate(
            (
                (library_layout.ROUTER, "library routing"),
                ("library/index.md", "library routing"),
                ("library/pages/0001.md", "library routing"),
                ("library/skills/extra/SKILL.md", "library inventory"),
                (".agents/skills/extra/SKILL.md", "discovery inventory"),
                ("library/find/__main__.py", "search program"),
                ("library/find/_package_ranking.py", "search program"),
                ("duplicate", "inconsistent source"),
                ("missing", "library routing"),
                ("downgrade", "inconsistent source"),
                ("drop-routing", "library routing"),
                ("unknown-routing", "routing version"),
            )
        ):
            manifest = json.loads(source.read(package_skills.MANIFEST))
            changed = tmp_path / f"changed-{index}.zip"
            with zipfile.ZipFile(changed, "x") as archive:
                if path == "duplicate":
                    manifest["skills"].append(dict(manifest["skills"][0], id="another"))
                elif path == "drop-routing":
                    del manifest["routing_version"]
                elif path == "unknown-routing":
                    manifest["routing_version"] = 27
                elif path == "downgrade":
                    manifest["schema_version"] = 1
                    del manifest["variant"]
                elif path == "missing":
                    del manifest["files"]["library/index.md"]
                else:
                    data = b"# Unexpected route\n"
                    manifest["files"][path] = {
                        "mode": "100644",
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                    }
                    package_skills.put(archive, path, data, "100644")
                for name in manifest["files"]:
                    if name != path:
                        package_skills.put(archive, name, source.read(name), manifest["files"][name]["mode"])
                package_skills.put(archive, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")
            with pytest.raises(ValueError, match=error):
                package_skills.verify(changed)


@pytest.mark.parametrize("library", [False, True])
def test_export_pins_checkout_citations_and_replays_adjusted_bytes(published_source, tmp_path, library):
    item = _maintained_fixture(published_source)
    report = "docs/research-component.md"
    name = f"{OVERLAY}/references/readme.md"
    source = b"[evidence](../../../../../docs/research-component.md#result)\r\n[same](../SKILL.md)\r\n"
    manifest_path = published_source / package_skills.OVERLAY_MANIFEST
    item["package_file_sha256"]["references/readme.md"] = package_skills.build_catalog.sha256_normalized_bytes(source)
    manifest_path.write_bytes(package_skills.json_bytes({"manifest_version": 1, "skills": [item]}))
    document = published_source / name
    document.parent.mkdir(exist_ok=True)
    document.write_bytes(source)
    _commit_fixture_paths(published_source, [name, package_skills.OVERLAY_MANIFEST])
    output = tmp_path / "cited.zip"
    with pytest.raises(ValueError, match="required package input"):
        package_skills.export(published_source, [ENTRY["id"]], output, library=library, maintained=True)
    assert not output.exists()
    research = published_source / report
    research.parent.mkdir(exist_ok=True)
    research.write_text("# Result\n", encoding="utf-8")
    _commit_fixture_paths(published_source, [report])
    document.write_bytes(b"Uncommitted content")
    outcome = package_skills.export(published_source, [ENTRY["id"]], output, library=library, maintained=True)
    copy = f"{OVERLAY}/provenance/checkout/references/readme.md"
    with zipfile.ZipFile(output) as archive:
        manifest = json.loads(archive.read(package_skills.MANIFEST))
        assert manifest["schema_version"] == 4 and manifest["library"] is library
        assert report not in manifest["files"]
        raw = package_skills.git_bytes(published_source, "show", f"HEAD:{name}")
        assert archive.read(copy) == raw
        target = f"{package_skills.citations.COLLECTION}/blob/{outcome['collection_commit']}/{report}#result"
        assert archive.read(name) == raw.replace(b"../../../../../docs/research-component.md#result", target.encode())
        assert b"[same](../SKILL.md)" in archive.read(name)
        tampered = tmp_path / "wrong.zip"
        data = b"[changed](../SKILL.md)\n"
        manifest["files"][name].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        with zipfile.ZipFile(tampered, "x") as changed:
            for path, row in manifest["files"].items():
                package_skills.put(changed, path, data if name == path else archive.read(path), row["mode"])
            package_skills.put(changed, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")
        with pytest.raises(ValueError, match="Installed citations differ"):
            package_skills.verify(tampered)
    destination = tmp_path / "moved"
    assert package_skills.extract(output, destination) == outcome
    assert (destination / copy).read_bytes() == raw


def test_checkout_citations_leave_code_policy_and_remote_links_alone():
    safe = (
        b"[policy](../../../../docs/agent-tools.md)\n[site](https://example.org)\n`[sample](../../../../docs/file.md)`"
    )
    assert package_skills.citations.render(OVERLAY, OVERLAY + "/SKILL.md", safe, "a" * 40) == (safe, set())
    for ambiguous in (
        b"[doc](../../../../docs/file.md)\n" + safe,
        b"[doc][id]\n\n[id]: ../../../../docs/file.md",
        b"[doc][id]\n\n[id]: ../../../../docs/file.md\n\n" + safe,
        b"[doc](../../../../unrelated/file.txt)",
    ):
        with pytest.raises(ValueError, match="citation"):
            package_skills.citations.render(OVERLAY, OVERLAY + "/SKILL.md", ambiguous, "a" * 40)


def test_find_and_export_bind_the_same_committed_package(published_source, tmp_path, monkeypatch, capsys):
    _maintained_fixture(published_source, True)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    for path in ("data/skills_catalog.json", "data/skill_risk_audit.json", package_skills.OVERLAY_MANIFEST):
        (published_source / path).write_bytes(b"private uncommitted changes")
    assert package_skills.main(["find", "example-maintained", "--maintained"]) == 0
    page = json.loads(capsys.readouterr().out)
    (result,) = page["matches"]
    assert page["total"] == 1 and page["next_offset"] is None
    assert result["id"] == ENTRY["id"]
    assert result["install_name"] == "example-skill"
    assert result["mirror_risk"] == "likely_non_working"
    assert result["maintained"] == {
        "install_name": "example-maintained",
        "entrypoint": f"{OVERLAY}/SKILL.md",
        "performance_status": "unbenchmarked",
    }
    output = tmp_path / "verified.zip"
    selection = ["export", "--skill", result["id"], "--maintained", "--output", str(output), "--expect-commit"]
    assert package_skills.main([*selection, "0" * 40]) == 1
    assert "HEAD differs" in capsys.readouterr().err and not output.exists()
    assert package_skills.main([*selection, page["collection_commit"]]) == 0
    assert package_skills.verify(output)["collection_commit"] == page["collection_commit"]


def test_find_excludes_checkout_only_packages(published_source):
    item = _maintained_fixture(published_source, False)
    item["overlay_path"] = "included/repaired/skills/example"
    manifest = package_skills.OVERLAY_MANIFEST
    (published_source / manifest).write_bytes(package_skills.json_bytes({"manifest_version": 1, "skills": [item]}))
    _commit_fixture_paths(published_source, [manifest])
    assert package_skills.find(published_source, "example", maintained=True)["matches"] == []
    (result,) = package_skills.find(published_source, ENTRY["id"])["matches"]
    assert result["maintained"] is None


@pytest.mark.parametrize(
    "path", ["data/source_lock.json", "data/skill_risk_audit.json", package_skills.OVERLAY_MANIFEST]
)
def test_lookup_rejects_mismatched_metadata(published_source, path):
    _maintained_fixture(published_source, False)
    target = published_source / path
    record = json.loads(target.read_bytes())
    if path == "data/source_lock.json":
        record["sources"][0]["skills"][0]["install_name"] = "wrong"
    elif path == "data/skill_risk_audit.json":
        record["skills"][0]["blocking_count"] = 0
    else:
        record["skills"][0]["source_file_sha256"] = "0" * 64
    target.write_bytes(package_skills.json_bytes(record))
    _commit_fixture_paths(published_source, [path])
    with pytest.raises(ValueError, match="source lock|mirror audit|provenance"):
        package_skills.find(published_source, "example")


def test_task_lookup_reads_only_committed_variant_and_reports_the_original_audit(published_source, monkeypatch, capsys):
    _maintained_fixture(published_source)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    for path in (ENTRY["mirrored_path"], OVERLAY):
        (published_source / path / "SKILL.md").write_text("private unpublished input", encoding="utf-8")
    assert package_skills.main(["find", "--task", "Could you follow the fixture?", "--maintained"]) == 0
    payload = json.loads(capsys.readouterr().out)
    (result,) = payload["matches"]
    assert payload["ranked_by"] == "maintained"
    assert result["maintained"]["description"] == "Check maintained instructions."
    assert result["mirror_risk"] == "likely_non_working"
    assert package_skills.find(published_source, "fixture", task=True)["matches"] == []
    assert package_skills.find(published_source, "private unpublished", task=True, maintained=True)["matches"] == []
    assert package_skills.find(published_source, "private unpublished", task=True)["matches"] == []
    assert package_skills.find(published_source, "portable", task=True)["matches"][0]["id"] == ENTRY["id"]
    assert package_skills.find(published_source, "portable", task=True, offset=1)["matches"] == []


@pytest.mark.parametrize("maintained", [False, True])
def test_task_lookup_rejects_source_drift(published_source, maintained):
    _maintained_fixture(published_source)
    path = (OVERLAY if maintained else ENTRY["mirrored_path"]) + "/SKILL.md"
    (published_source / path).write_bytes(b"Changed after recording\n")
    _commit_fixture_paths(published_source, [path])
    with pytest.raises(ValueError, match="Instruction digest"):
        package_skills.find(published_source, "test", task=True, maintained=maintained)


@pytest.mark.parametrize("query", ["", "  ", "X" * 4097], ids=["missing", "blank", "overlong"])
def test_invalid_task_stops_before_reading_any_repository(tmp_path, query):
    with pytest.raises(ValueError, match="Task search"):
        package_skills.find(tmp_path, query, task=True)


def test_git_path_batches_preserve_groups_and_count_utf8(monkeypatch):
    monkeypatch.setattr(package_skills, "MAX_GIT_PATH_BYTES", 10)
    assert list(package_skills._path_batches([("a", "b"), ("c",), ("d",)])) == [["a", "b"], ["c", "d"]]
    with pytest.raises(ValueError, match="argument budget"):
        list(package_skills._path_batches([("é" * 4,)]))
