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
import compare_portable_layouts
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
    # This template is copied immediately after commit, including the object database.
    # Git maintenance inherits gc.autoDetach in this isolated repository.
    git("config", "--local", "gc.autoDetach", "false")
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


def test_package_template_finishes_maintenance_before_copy(published_source_template, published_source):
    for root in (published_source_template, published_source):
        assert package_skills.git_bytes(root, "config", "--local", "--bool", "gc.autoDetach") == b"false\n"
        assert not (root / ".git/objects/maintenance.lock").exists()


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
        ("[Agent tools](", "[Agent tools](wrong-route)\n\n", "Agent tools link"),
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


@pytest.mark.parametrize("object_spec", ["HEAD^{tree}", "HEAD:data/skills_catalog.json"])
def test_assembly_rejects_non_commit_ids_before_selection(
    published_source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, object_spec: str
) -> None:
    revision = package_skills.git_bytes(published_source, "rev-parse", object_spec).decode().strip()
    output = tmp_path / "invalid.zip"
    monkeypatch.setattr(package_skills, "selected_rows", lambda *_: pytest.fail("Read from an unverified revision"))
    with pytest.raises(subprocess.CalledProcessError):
        package_skills.assemble(published_source, revision, [ENTRY["id"]], output)
    assert not output.exists()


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


@pytest.mark.parametrize("library", [False, True])
@pytest.mark.parametrize("linux", [False, True])
def test_rebuild_verifies_selected_package_from_commit(
    published_source: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    library: bool,
    linux: bool,
) -> None:
    path = tmp_path / "package.zip"
    report = package_skills.export(published_source, [ENTRY["id"]], path, library=library, linux_cocoindex=linux)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    assert package_skills.main(["verify", str(path), "--rebuild"]) == 0
    assert json.loads(capsys.readouterr().out) == {**report, "manifest_reproduced": True}
    assert package_skills.verify(path) == report


def test_preflight_checks_only_the_selected_tree_without_export(published_source, monkeypatch, capsys):
    item = _maintained_fixture(published_source, False)
    tree = package_skills.git_bytes(published_source, "rev-parse", "HEAD^{tree}").decode().strip()
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    monkeypatch.setattr(package_skills, "assemble", lambda *_args, **_kwargs: pytest.fail("unexpected ZIP"))
    source = published_source / ORIGINAL
    source.write_bytes(b"uncommitted change")
    assert package_skills.main(["preflight", "--tree", tree, "--skill", ENTRY["id"]]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["collection_tree"] == tree and "collection_commit" not in report
    assert report["scope"] == "maintained_inputs"
    (row,) = report["skills"]
    assert row["id"] == ENTRY["id"] and row["files"] == len(item["package_file_sha256"])
    assert row["original_raw_sha256"] == item["original_raw_sha256"]
    assert row["bytes"] == sum(len(data) for *_, data in package_skills.snapshot(published_source, tree, OVERLAY))
    package_skills.git_bytes(published_source, "add", "--", ORIGINAL)
    changed = package_skills.git_bytes(published_source, "write-tree").decode().strip()
    with pytest.raises(ValueError, match="committed package bytes"):
        package_skills.preflight(published_source, changed, [ENTRY["id"]])


@pytest.mark.parametrize("layout", ["direct", "library"])
@pytest.mark.parametrize("linux", [False, True])
@pytest.mark.parametrize("original", [False, True])
def test_layout_preflight_matches_export_without_opening_a_zip(
    published_source, tmp_path, monkeypatch, capsys, layout, linux, original
):
    if not original:
        _maintained_fixture(published_source)
    tree = package_skills.git_bytes(published_source, "rev-parse", "HEAD^{tree}").decode().strip()
    package = tmp_path / "verified.zip"
    ids = [ENTRY["id"]]
    report = package_skills.export(
        published_source, ids, package, maintained=not original, library=layout == "library", linux_cocoindex=linux
    )
    with package_skills.zipfile.ZipFile(package) as archive:
        size = sum(item.file_size for item in archive.infolist())
        raw = archive.read(package_skills.MANIFEST)
        manifest = json.loads(raw)
        del manifest["collection_commit"]
        manifest["collection_tree"] = tree
        preview = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    monkeypatch.setattr(package_skills.zipfile, "ZipFile", lambda *_a, **_kw: pytest.fail("unexpected ZIP"))
    args = ["preflight", "--tree", tree, "--skill", ENTRY["id"], "--layout", layout]
    if original:
        args.append("--original")
    assert package_skills.main(args + (["--linux-cocoindex"] if linux else [])) == 0
    assert json.loads(capsys.readouterr().out) == {
        "scope": "original_layout" if original else "maintained_layout",
        "collection_tree": tree,
        "layout": layout,
        "linux_cocoindex": linux,
        "skills": 1,
        "files": report["files"],
        "uncompressed_bytes": size,
        "preview_uncompressed_bytes": size - len(raw) + len(preview),
        "manifest_sha256": hashlib.sha256(preview).hexdigest(),
        "checkout_targets": 0,
    }


def test_original_preflight_requires_layout_and_explicit_ids(published_source, monkeypatch, capsys):
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    tree = package_skills.git_bytes(published_source, "rev-parse", "HEAD^{tree}").decode().strip()
    args = ["preflight", "--tree", tree, "--original"]
    for options, message in (
        (["--all-portable", "--layout", "direct"], "explicit"),
        (["--skill", ENTRY["id"]], "layout"),
        (["--skill", ENTRY["id"], "--layout", "direct", "--inline"], "maintained"),
    ):
        assert package_skills.main(args + options) == 1
        assert message in capsys.readouterr().err


def test_all_portable_preflight_uses_tree_and_reports_repairs(published_source, monkeypatch, capsys):
    item = _maintained_fixture(published_source)
    repair = {**item, "skill_id": "checkout-only", "overlay_path": "included/repaired/skills/example"}
    manifest = package_skills.OVERLAY_MANIFEST
    path = published_source / manifest
    path.write_bytes(package_skills.json_bytes({"manifest_version": 1, "skills": [repair, item]}))
    package_skills.git_bytes(published_source, "-c", "core.autocrlf=false", "add", "--", manifest)
    tree = package_skills.git_bytes(published_source, "write-tree").decode().strip()
    path.write_bytes(b"uncommitted")
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    reads = []
    read = package_skills.git_bytes

    def trace(root, *args):
        reads.append(args)
        return read(root, *args)

    monkeypatch.setattr(package_skills, "git_bytes", trace)
    args = ["preflight", "--tree", tree, "--all-portable", "--layout"]
    for mode, flags in (
        ("direct", ["direct"]),
        ("inline", ["direct", "--inline"]),
        ("library", ["library", "--linux-cocoindex"]),
    ):
        reads.clear()
        assert package_skills.main([*args, *flags]) == 0
        assert reads.count(("cat-file", "-t", tree)) == 1
        assert reads.count(("show", f"{tree}:{manifest}")) == 1
        runtime_reads = [call for call in reads if "ls-tree" in call and package_skills.RUNTIME_PATHS[0] in call]
        assert len(runtime_reads) == 1
        assert set(library_layout.SEARCH_FILES).intersection(runtime_reads[0]) == (
            set(library_layout.SEARCH_FILES) if mode == "library" else set()
        )
        preview = capsys.readouterr().out
        report = json.loads(preview)
        assert report["collection_tree"] == tree and report["skills"] == 1
        assert report["checkout_only_ids"] == ["checkout-only"]
        for host in ("Linux", "Windows"):
            directory = published_source / f"layouts-{host}"
            directory.mkdir(exist_ok=True)
            (directory / f"{mode}.json").write_text(preview, encoding="utf-8")
    assert compare_portable_layouts.compare(published_source, tree) == []
    reads.clear()
    assert package_skills.main(args[:-1]) == 0
    inputs = json.loads(capsys.readouterr().out)
    assert inputs["checkout_only_ids"] == ["checkout-only"]
    assert [row["id"] for row in inputs["skills"]] == [ENTRY["id"]]
    assert reads.count(("cat-file", "-t", tree)) == 1
    assert reads.count(("show", f"{tree}:{manifest}")) == 1
    with pytest.raises(ValueError, match="explicit"):
        package_skills.preflight(published_source, tree, [ENTRY["id"]], all_portable=True)
    with pytest.raises(SystemExit) as conflict:
        package_skills.main([*args, "direct", "--inline", "--skill", ENTRY["id"]])
    assert conflict.value.code == 2
    path.write_bytes(package_skills.json_bytes({"manifest_version": 1, "skills": [repair]}))
    package_skills.git_bytes(published_source, "-c", "core.autocrlf=false", "add", "--", manifest)
    empty_tree = package_skills.git_bytes(published_source, "write-tree").decode().strip()
    assert package_skills.main(["preflight", "--tree", empty_tree, "--all-portable"]) == 1
    assert "no portable maintained skills" in capsys.readouterr().err


@pytest.mark.parametrize("bad_path", ["included/improved/skils/example", "included/improved/skills/../example", None])
def test_portable_selection_refuses_unrecognized_roots(bad_path):
    with pytest.raises(ValueError, match="overlay path"):
        package_skills._portable_selection(
            {"manifest_version": 1, "skills": [{"skill_id": "a", "overlay_path": bad_path}]}
        )


def test_portable_selection_refuses_duplicate_ids_even_across_roots():
    rows = [{"skill_id": "a", "overlay_path": f"included/{root}/skills/demo"} for root in ("improved", "repaired")]
    with pytest.raises(ValueError, match="identifier"):
        package_skills._portable_selection({"manifest_version": 1, "skills": rows})


@pytest.mark.parametrize("maintained", [False, True])
def test_export_batches_runtime_with_skills_without_changing_archive(
    published_source, tmp_path, monkeypatch, maintained
):
    if maintained:
        _maintained_fixture(published_source)
    calls = []
    snapshot = package_skills.snapshot

    def observe(root, revision, *paths, **kwargs):
        calls.append(paths)
        yield from snapshot(root, revision, *paths, **kwargs)

    monkeypatch.setattr(package_skills, "snapshot", observe)
    combined = tmp_path / "combined.zip"
    split = tmp_path / "split.zip"
    options = dict(maintained=maintained, library=True, linux_cocoindex=True)
    package_skills.export(published_source, [ENTRY["id"]], combined, **options)
    runtime = sorted(
        (*package_skills.RUNTIME_PATHS, *package_skills.LINUX_COCOINDEX_PATHS, *library_layout.SEARCH_FILES)
    )
    skills = [OVERLAY] if maintained else [ENTRY["mirrored_path"], ENTRY["agent_ready_path"]]
    assert tuple(runtime + skills) in calls
    calls.clear()
    monkeypatch.setattr(package_skills, "MAX_GIT_PATH_BYTES", sum(len(path.encode()) + 3 for path in runtime))
    package_skills.export(published_source, [ENTRY["id"]], split, **options)
    assert tuple(runtime) in calls and tuple(skills) in calls
    assert split.read_bytes() == combined.read_bytes()


def test_layout_preflight_finds_missing_runtime_in_index_only(published_source):
    _maintained_fixture(published_source)
    ids = [ENTRY["id"]]
    package_skills.git_bytes(published_source, "rm", "--cached", "--", package_skills.RUNTIME_PATHS[0])
    tree = package_skills.git_bytes(published_source, "write-tree").decode().strip()
    assert package_skills.preflight(published_source, tree, ids)["skills"]
    for layout in ("direct", "library"):
        with pytest.raises(ValueError, match="required package input"):
            package_skills.preflight(published_source, tree, ids, layout=layout)
    # A Git pathspec also matches descendants. A directory cannot stand in for the required launcher.
    launcher = published_source / package_skills.RUNTIME_PATHS[0]
    launcher.unlink()
    launcher.mkdir()
    (launcher / "child.txt").write_bytes(b"fixture")
    package_skills.git_bytes(published_source, "add", "--", package_skills.RUNTIME_PATHS[0])
    tree = package_skills.git_bytes(published_source, "write-tree").decode().strip()
    with pytest.raises(ValueError, match="Package runtime"):
        package_skills.preflight(published_source, tree, ids, layout="direct")
    with pytest.raises(ValueError, match="Choose direct or library"):
        package_skills.preflight(published_source, tree, ids, layout="other")
    with pytest.raises(ValueError, match="Select a layout"):
        package_skills.preflight(published_source, tree, ids, linux_cocoindex=True)


def test_preflight_refuses_invalid_scope(published_source):
    git = package_skills.git_bytes
    tree = git(published_source, "rev-parse", "HEAD^{tree}").decode().strip()
    for value in ("HEAD", tree[:12], git(published_source, "rev-parse", "HEAD").decode().strip()):
        with pytest.raises(ValueError, match="tree ID"):
            package_skills.preflight(published_source, value, [ENTRY["id"]])
    for ids in ([], [ENTRY["id"], ENTRY["id"]]):
        with pytest.raises(ValueError, match="distinct"):
            package_skills.preflight(published_source, tree, ids)


def test_preflight_and_export_reject_trailing_undeclared_file(published_source, tmp_path):
    _maintained_fixture(published_source, False)
    extra = OVERLAY + "/zzz-unexpected"
    (published_source / extra).write_bytes(b"extra")
    _commit_fixture_paths(published_source, [extra])
    tree = package_skills.git_bytes(published_source, "rev-parse", "HEAD^{tree}").decode().strip()
    with pytest.raises(ValueError, match="trailing package resource"):
        package_skills.preflight(published_source, tree, [ENTRY["id"]])
    output = tmp_path / "invalid.zip"
    with pytest.raises(ValueError, match="trailing package resource"):
        package_skills.export(published_source, [ENTRY["id"]], output, maintained=True)
    assert not output.exists()


@pytest.mark.parametrize("split", [False, True])
def test_overlay_stream_retains_git_order_across_batches(published_source, monkeypatch, split):
    paths = [ENTRY["mirrored_path"], "artifacts/source-notices", "data"]
    expected = [file for path in paths for file in package_skills.snapshot(published_source, "HEAD", path)]
    if split:
        monkeypatch.setattr(package_skills, "MAX_GIT_PATH_BYTES", max(len(p.encode()) for p in paths) + 3)
    calls = []
    snapshot = package_skills.snapshot

    def trace(*args, **kwargs):
        calls.append(args[2:])
        return snapshot(*args, **kwargs)

    monkeypatch.setattr(package_skills, "snapshot", trace)
    items = [{"overlay_path": path} for path in paths]
    assert list(package_skills._overlay_stream(published_source, "HEAD", items)) == expected
    assert [p for batch in calls for p in batch] == paths
    assert len(calls) == (2 if split else 1)


@pytest.mark.parametrize("library", [False, True])
def test_rebuild_maintained_from_historical_provenance(published_source: Path, tmp_path: Path, library: bool) -> None:
    _maintained_fixture(published_source, True)
    path = tmp_path / "maintained.zip"
    report = package_skills.export(published_source, [ENTRY["id"]], path, maintained=True, library=library)
    assert package_skills.verify(path, rebuild_from=published_source) == {**report, "manifest_reproduced": True}


@pytest.mark.parametrize("digest", [None, 42, "a" * 63, "Z" * 64])
def test_legacy_overlay_identifies_missing_or_invalid_digest(published_source: Path, digest: object) -> None:
    item = _maintained_fixture(published_source, False)
    if digest is None:
        del item["original_raw_sha256"]
    else:
        item["original_raw_sha256"] = digest
    with pytest.raises(ValueError, match="missing or invalid original_raw_sha256"):
        package_skills.committed_overlay({"manifest_version": 1, "skills": [item]}, ENTRY["id"])


@pytest.mark.parametrize("change", ["tree", "readme"])
def test_standalone_verification_does_not_prove_reproducibility(
    published_source: Path,
    tmp_path: Path,
    change: str,
) -> None:
    source, changed = tmp_path / "source.zip", tmp_path / "changed.zip"
    package_skills.export(published_source, [ENTRY["id"]], source)
    replacement = b"Different installation guide"
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(changed, "x") as output:
        for member in original.infolist():
            data = original.read(member)
            if change == "readme" and member.filename == "README.md":
                data = replacement
            if member.filename == package_skills.MANIFEST:
                manifest = json.loads(data)
                if change == "tree":
                    tree = package_skills.git_bytes(published_source, "rev-parse", "HEAD^{tree}")
                    manifest["collection_commit"] = tree.decode().strip()
                else:
                    manifest["files"]["README.md"].update(
                        bytes=len(replacement), sha256=hashlib.sha256(replacement).hexdigest()
                    )
                data = package_skills.json_bytes(manifest)
            output.writestr(member, data)
    assert "manifest_reproduced" not in package_skills.verify(changed)
    if change == "tree":
        with pytest.raises(subprocess.CalledProcessError):
            package_skills.verify(changed, rebuild_from=published_source)
    else:
        with pytest.raises(ValueError, match="recorded commit rebuild"):
            package_skills.verify(changed, rebuild_from=published_source)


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


def test_verify_installed(published_source: Path, tmp_path: Path, monkeypatch, capsys) -> None:
    package = tmp_path / "skills.zip"
    root = tmp_path / "installed skills"
    report = package_skills.export(published_source, ["example-skill"], package)
    package_skills.extract(package, root)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    args = ["verify", str(package), "--installed", str(root)]
    missing = tmp_path / "private-directory-name"
    assert package_skills.main([*args[:-1], str(missing)]) == 1
    failure = capsys.readouterr()
    assert "Cannot read installation" in failure.err and missing.name not in failure.err
    assert not missing.exists()
    assert package_skills.main([*args, "--rebuild"]) == 0
    assert json.loads(capsys.readouterr().out) == {**report, "manifest_reproduced": True, "installation_verified": True}

    for target in (root / "AGENTS.md", root / "package-manifest.json"):
        original = target.read_bytes()
        modified = bytes([original[0] ^ 1]) + original[1:]
        target.write_bytes(modified)
        assert package_skills.main(args) == 1
        failure = capsys.readouterr()
        assert "digest differs" in failure.err and not failure.out
        assert target.read_bytes() == modified
        target.write_bytes(original)

    extra = root / "unrelated-private-name"
    extra.mkdir()
    assert package_skills.main(args) == 1
    failure = capsys.readouterr()
    assert "Unexpected installation entry" in failure.err and extra.name not in failure.err
    assert extra.is_dir()
    extra.rmdir()
    (root / "AGENTS.md").unlink()
    with pytest.raises(ValueError, match="Missing installed file"):
        package_skills.verify(package, installed=root)
    assert package_skills.verify(package) == report


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission preservation")
@pytest.mark.parametrize("filename", ["run.sh", "README.md", package_skills.MANIFEST])
def test_extract_rejects_silently_changed_modes(published_source, tmp_path, monkeypatch, filename):
    archive = tmp_path / "skills.zip"
    destination = tmp_path / "installed"
    package_skills.export(published_source, [ENTRY["id"]], archive)
    chmod = Path.chmod

    def change_mode(path, mode):
        # Simulate a mount that reports success but cannot retain executable bits.
        chmod(path, mode ^ 0o111 if path.name == filename else mode)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "chmod", change_mode)
        with pytest.raises(ValueError, match="POSIX permissions"):
            package_skills.extract(archive, destination)
    assert not destination.exists()
    assert not list(tmp_path.glob(".skill-install-*"))
    package_skills.extract(archive, destination)
    assert package_skills.verify(archive, installed=destination)["installation_verified"]


def test_installed_file_identity(published_source: Path, tmp_path: Path) -> None:
    if sys.platform == "win32":
        pytest.skip("POSIX links, permissions and special files")
    package = tmp_path / "skills.zip"
    root = tmp_path / "installed"
    package_skills.export(published_source, ["example-skill"], package)
    package_skills.extract(package, root)
    target = root / "AGENTS.md"
    target.chmod(0o600)
    with pytest.raises(ValueError, match="permissions"):
        package_skills.verify(package, installed=root)
    target.chmod(0o644)
    copy = tmp_path / "original"
    target.rename(copy)
    for create in (lambda: target.symlink_to(copy), lambda: target.hardlink_to(copy), lambda: os.mkfifo(target)):
        create()
        with pytest.raises(ValueError, match="file type"):
            package_skills.verify(package, installed=root)
        target.unlink()
    copy.rename(target)
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    with pytest.raises(ValueError, match="directory"):
        package_skills.verify(package, installed=alias)
    assert package_skills.verify(package, installed=root)["installation_verified"] is True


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


@pytest.mark.parametrize("library", [False, True])
def test_original_export_keeps_explicit_invocation(published_source, tmp_path, library):
    source = ENTRY["mirrored_path"] + "/SKILL.md"
    wrapper = ENTRY["agent_ready_path"]
    path = published_source / source
    original = package_skills.git_bytes(published_source, "show", f"HEAD:{source}")
    path.write_bytes(original.replace(b"---\n", b"---\ndisable-model-invocation: true\n", 1))
    _commit_fixture_paths(published_source, [source])
    package = tmp_path / "manual.zip"
    with pytest.raises(ValueError, match="header"):
        package_skills.export(published_source, [ENTRY["id"]], package, library=library)
    entry = dict(ENTRY, frontmatter_keys=["name", "description", "disable-model-invocation"])
    rendered = package_skills.build_catalog.render_agent_ready_skill(entry, root=published_source)
    (published_source / wrapper).write_bytes(rendered.encode())
    _commit_fixture_paths(published_source, [wrapper])
    report = package_skills.export(published_source, [ENTRY["id"]], package, library=library)
    assert package_skills.verify(package, rebuild_from=published_source)["manifest_reproduced"]
    assert package_skills.verify(package) == report
    with zipfile.ZipFile(package) as archive:
        skill = json.loads(archive.read(package_skills.MANIFEST))["skills"][0]
        raw = archive.read(skill["entrypoint"])
        assert package_skills.parse(raw.decode())[0]["disable-model-invocation"] is True
        assert b"Use only on explicit request." in raw
        with zipfile.ZipFile(tmp_path / "stripped.zip", "w") as stripped:
            stripped.writestr(skill["entrypoint"], raw.replace(b"disable-model-invocation: true\n", b""))
            stripped.writestr(skill["source_entrypoint"], archive.read(skill["source_entrypoint"]))
    with zipfile.ZipFile(tmp_path / "stripped.zip") as stripped, pytest.raises(ValueError, match="wrapper"):
        package_skills._verify_wrapper(stripped, skill, False)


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


def _maintained_fixture(
    root: Path, historical: bool = False, upstream: str | None = None, *, manual_only: bool = False
) -> dict[str, Any]:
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
            b"\nFollow [the fixture](scripts/run.sh). Use `check` to run the test.\n"
        ),
        f"{OVERLAY}/LICENSE": b"Fixture license notice\n",
        OVERLAY_SCRIPT: b"#!/bin/sh\nexit 0\n",
        ".gitattributes": f"{ORIGINAL} -text\n".encode(),
        "data/skills_catalog.json": package_skills.json_bytes([current_entry]),
    }
    if historical:
        if manual_only:
            original = original.replace(b"---\r\n", b"---\r\ndisable-model-invocation: true\r\n", 1)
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
        "original_raw_sha256": hashlib.sha256(original).hexdigest(),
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


@pytest.mark.parametrize("library", [False, True])
@pytest.mark.parametrize("historical", [False, True])
def test_export_rejects_normalized_original_drift(published_source, tmp_path, library, historical):
    item = _maintained_fixture(published_source, historical)
    original = published_source / ORIGINAL
    raw = original.read_bytes()
    changed = raw.replace(b"\r\n", b"\n")
    assert changed != raw
    assert package_skills.build_catalog.sha256_normalized_bytes(changed) == item["source_file_sha256"]
    original.write_bytes(changed)
    _commit_fixture_paths(published_source, [ORIGINAL], OVERLAY_SCRIPT)
    output = tmp_path / "changed.zip"
    with pytest.raises(ValueError, match="original provenance bytes"):
        package_skills.export(published_source, [ENTRY["id"]], output, maintained=True, library=library)
    assert not output.exists()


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


def test_inline_maintained_export_preserves_original_and_resolves_links(published_source, tmp_path):
    _maintained_fixture(published_source)
    output = tmp_path / "inline.zip"
    report = package_skills.export(published_source, [ENTRY["id"]], output, maintained=True, inline=True)
    assert report["inline"] is True
    assert package_skills.verify(output, rebuild_from=published_source)["manifest_reproduced"] is True
    destination = tmp_path / "Moved Ω"
    assert package_skills.extract(output, destination) == report
    manifest = json.loads((destination / package_skills.MANIFEST).read_bytes())
    [skill] = manifest["skills"]
    entry = destination / skill["entrypoint"]
    source = destination / skill["maintained_entrypoint"]
    assert source.read_bytes() == (published_source / OVERLAY / "SKILL.md").read_bytes()
    link = f"../../../{OVERLAY}/scripts/run.sh"
    assert f"Follow [the fixture]({link})." in entry.read_text(encoding="utf-8")
    assert (entry.parent / link).samefile(destination / OVERLAY_SCRIPT)
    assert (entry.parent / "../../../docs/agent-tools.md").is_file()
    changed = tmp_path / "changed.zip"
    with zipfile.ZipFile(output) as original, zipfile.ZipFile(changed, "x") as replacement:
        for item in original.infolist():
            if item.filename == package_skills.MANIFEST:
                continue
            data = original.read(item)
            if item.filename == skill["entrypoint"]:
                data = data.replace(b"Follow", b"Ignore")
                manifest["files"][item.filename]["sha256"] = hashlib.sha256(data).hexdigest()
            replacement.writestr(item, data)
        package_skills.put(replacement, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")
    with pytest.raises(ValueError, match="wrapper"):
        package_skills.verify(changed)


@pytest.mark.parametrize("library,maintained", [(True, True), (True, False), (False, False)])
def test_inline_rejects_non_direct_or_original_exports(published_source, tmp_path, library, maintained):
    output = tmp_path / "unsupported.zip"
    with pytest.raises(ValueError, match="direct maintained"):
        package_skills.export(
            published_source, [ENTRY["id"]], output, maintained=maintained, library=library, inline=True
        )
    assert not output.exists()


def test_inline_relocation_preserves_examples_and_url_suffixes():
    move = package_skills.citations.inline_body
    source, entry = "included/improved/skills/demo/SKILL.md", ".agents/skills/demo/SKILL.md"
    body = "[one](doc.md?q=yes#id) [two](doc.md?q=yes#id) [web](https://example.org) `[example](x)`"
    assert move(body, source, entry) == body.replace("(doc.md", "(../../../included/improved/skills/demo/doc.md")
    for bad in (" ", "[x](doc.md) `[code](doc.md)`", "[ref][id]\n\n[id]: doc.md", "[x](/doc.md)"):
        with pytest.raises(ValueError):
            move(bad, source, entry)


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


@pytest.mark.parametrize("library", [False, True])
@pytest.mark.parametrize("maintained", [False, True])
@pytest.mark.parametrize("change", ["link", "layout"])
def test_project_instructions_must_route_the_installed_package(published_source, tmp_path, library, maintained, change):
    if maintained:
        _maintained_fixture(published_source)
    original, changed = tmp_path / "correct.zip", tmp_path / "wrong-route.zip"
    package_skills.export(published_source, [ENTRY["id"]], original, maintained=maintained, library=library)
    with zipfile.ZipFile(original) as clean, zipfile.ZipFile(changed, "x") as altered:
        manifest = json.loads(clean.read(package_skills.MANIFEST))
        for item in clean.infolist():
            if item.filename == package_skills.MANIFEST:
                continue
            data = clean.read(item)
            if item.filename == "AGENTS.md":
                assert b"(docs/agent-tools.md)" in data
                assert (b"skill-library/SKILL.md" in data) is library
                data = (
                    data.replace(b"docs/agent-tools.md", b"docs/missing.md")
                    if change == "link"
                    else package_skills.project_instructions(not library)
                )
                manifest["files"][item.filename].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            altered.writestr(item, data)
        package_skills.put(altered, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")
    destination = tmp_path / "installation"
    with pytest.raises(ValueError, match="project instructions"):
        package_skills.verify(changed)
    with pytest.raises(ValueError, match="project instructions"):
        package_skills.extract(changed, destination)
    assert not destination.exists()


@pytest.mark.parametrize("library", [False, True])
@pytest.mark.parametrize(
    ("maintained", "before", "after"),
    [
        (True, "[maintained instructions](", "[maintained instructions](../wrong/"),
        (True, "source_skill_id: ", "source_skill_id: other-"),
        (False, '  source_mirror: "', '  source_mirror: "../wrong/'),
        (False, "- Source mirror: `", "- Source mirror: `../wrong/"),
        (False, "  category:", "  extra: field\n  category:"),
        (False, "Use this skill when", "Read details; open `wrong` only when needed. Use this skill when"),
        (False, "- Source commit: `", "- Source commit: `different-"),
        (False, "  source_skill_id: ", "  source_skill_id: other-"),
        (False, "[Agent tools](", "[Agent tools](../wrong/"),
        (False, "[Static benchmark results](", "[Static benchmark results](../wrong/"),
    ],
)
def test_wrong_wrapper_with_matching_digest_is_not_deliverable(
    published_source: Path, tmp_path: Path, library: bool, maintained: bool, before: str, after: str
) -> None:
    if maintained:
        _maintained_fixture(published_source)
    original, changed = tmp_path / "correct.zip", tmp_path / "misrouted.zip"
    package_skills.export(published_source, [ENTRY["id"]], original, maintained=maintained, library=library)
    with zipfile.ZipFile(original) as clean, zipfile.ZipFile(changed, "x") as altered:
        manifest = json.loads(clean.read(package_skills.MANIFEST))
        wrapper = manifest["skills"][0]["entrypoint"]
        for item in clean.infolist():
            if item.filename == package_skills.MANIFEST:
                continue
            data = clean.read(item)
            if item.filename == wrapper:
                assert data.count(before.encode()) == 1
                data = data.replace(before.encode(), after.encode())
                manifest["files"][wrapper].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            altered.writestr(item, data)
        package_skills.put(altered, package_skills.MANIFEST, package_skills.json_bytes(manifest), "100644")
    destination = tmp_path / "installation"
    with pytest.raises(ValueError, match="wrapper"):
        package_skills.verify(changed)
    with pytest.raises(ValueError, match="wrapper"):
        package_skills.extract(changed, destination)
    assert not destination.exists()


@pytest.mark.parametrize("maintained", [True, False])
def test_wrapper_verification_accepts_exact_byte_limit(
    published_source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, maintained: bool
) -> None:
    if maintained:
        _maintained_fixture(published_source)
    package = tmp_path / "package.zip"
    package_skills.export(published_source, [ENTRY["id"]], package, maintained=maintained)
    with zipfile.ZipFile(package) as archive:
        skill = json.loads(archive.read(package_skills.MANIFEST))["skills"][0]
        size = archive.getinfo(skill["entrypoint"]).file_size
    monkeypatch.setattr(package_skills, "MAX_WRAPPER_BYTES", size)
    assert package_skills.verify(package)["skills"] == 1
    monkeypatch.setattr(package_skills, "MAX_WRAPPER_BYTES", size - 1)
    with pytest.raises(ValueError, match="wrapper"):
        package_skills.verify(package)


def test_original_invocation_ignores_body_and_checks_header_boundary():
    manual_only = package_skills.build_catalog.manual_invocation
    header = b"\xef\xbb\xbf---\ndisable-model-invocation: true\n---"
    assert not manual_only(b"---\nname: example\n---\ndisable-model-invocation: true")
    assert not manual_only(header.replace(b"true", b"false"))
    assert manual_only(header + b"\n\xff")
    with pytest.raises(ValueError, match="boolean"):
        manual_only(header.replace(b"true", b"'false'"))
    assert manual_only(header, len(header))
    with pytest.raises(ValueError, match="oversized"):
        manual_only(header + b"more\n---\n", len(header))


@pytest.mark.parametrize(("library", "inline"), [(False, False), (False, True), (True, False)])
def test_maintained_invocation_uses_pinned_original(published_source, tmp_path, library, inline):
    _maintained_fixture(published_source, historical=True, manual_only=True)
    package = tmp_path / "manual.zip"
    package_skills.export(published_source, [ENTRY["id"]], package, maintained=True, library=library, inline=inline)
    with zipfile.ZipFile(package) as archive:
        skill = json.loads(archive.read(package_skills.MANIFEST))["skills"][0]
        wrapper = skill["entrypoint"]
        raw = archive.read(wrapper)
        assert package_skills.parse(raw.decode())[0]["disable-model-invocation"] is True
        package_skills._verify_wrapper(archive, skill, True, inline=inline)
        with zipfile.ZipFile(tmp_path / "stripped.zip", "w") as stripped:
            stripped.writestr(wrapper, raw.replace(b"disable-model-invocation: true\n", b""))
            for key in ("maintained_entrypoint", "source_entrypoint"):
                stripped.writestr(skill[key], archive.read(skill[key]))
    with zipfile.ZipFile(tmp_path / "stripped.zip") as stripped, pytest.raises(ValueError, match="wrapper"):
        package_skills._verify_wrapper(stripped, skill, True, inline=inline)


def test_wrapper_verification_uses_only_bounded_maintained_frontmatter(published_source, tmp_path, monkeypatch):
    _maintained_fixture(published_source)
    package = tmp_path / "package.zip"
    package_skills.export(published_source, [ENTRY["id"]], package, maintained=True, library=True)
    with zipfile.ZipFile(package) as archive:
        skill = json.loads(archive.read(package_skills.MANIFEST))["skills"][0]
        wrapper = skill["entrypoint"]
        limit = archive.getinfo(wrapper).file_size
        with pytest.raises(ValueError, match="wrapper"):
            package_skills._verify_wrapper(archive, dict(skill, search_description="Different"), True)
        header, fence, _ = archive.read(skill["maintained_entrypoint"]).partition(b"\n---\n")
        data = archive.read(wrapper)
    monkeypatch.setattr(package_skills, "MAX_WRAPPER_BYTES", limit)
    for extra in (0, 1):
        padded = header.ljust(limit - len(fence) + extra) + fence + b"Body outside the header budget."
        with zipfile.ZipFile(tmp_path / "bounded.zip", "w") as fixture:
            fixture.writestr(wrapper, data)
            fixture.writestr(skill["maintained_entrypoint"], padded)
            fixture.writestr(skill["source_entrypoint"], b"Original without a header.")
        with zipfile.ZipFile(tmp_path / "bounded.zip") as fixture:
            if extra:
                with pytest.raises(ValueError, match="wrapper"):
                    package_skills._verify_wrapper(fixture, skill, True)
            else:
                package_skills._verify_wrapper(fixture, skill, True)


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
    router_text = (install / library_layout.ROUTER).read_text(encoding="utf-8")
    assert "disable-model-invocation: true" in router_text and "explicitly requests that skill" in router_text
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
    for path in ("README.md", library_layout.ROUTER):
        assert "--details" in (install / path).read_text(encoding="utf-8")
        guidance = (install / path).read_text(encoding="utf-8")
        assert "Start with unfiltered" in guidance and "--focused" in guidance
        assert "--varied" in guidance and "--distinct" in guidance
        assert "--offset 3" in guidance
        assert "nonempty filtered list can omit" in guidance
        assert "--explain" in (install / path).read_text(encoding="utf-8")
    for args in (["--id", skill["id"]], ["--task", "maintained" if maintained else "portable"]):
        result = subprocess.run([*command, *args], cwd=tmp_path, check=True, capture_output=True, timeout=15)
        assert json.loads(result.stdout) == {
            "matches": [{"entrypoint": skill["entrypoint"], "preview": skill["preview"]}],
            "more": False,
        }
        full = subprocess.run([*command, *args, "--details"], cwd=tmp_path, check=True, capture_output=True, timeout=15)
        focused = subprocess.run([*command, *args, "--focused"], cwd=tmp_path, capture_output=True, timeout=15)
        if args[0] == "--id":
            assert focused.returncode == 2 and not focused.stdout
            assert "--task" in json.loads(focused.stderr)["error"]
        else:
            assert focused.returncode == 0
            assert json.loads(focused.stdout) == json.loads(result.stdout)
            batch = subprocess.run(
                [*command, *args, "--also", "zznomatchzz", "--also", args[1]],
                cwd=tmp_path,
                check=True,
                capture_output=True,
                timeout=15,
            )
            single = json.loads(result.stdout)
            assert json.loads(batch.stdout) == {"pages": [single, {"matches": [], "more": False}, single]}
        explained = subprocess.run(
            [*command, *args, "--details", "--explain"], cwd=tmp_path, capture_output=True, timeout=15
        )
        if args[0] == "--task":
            later = subprocess.run(
                [*command, *args, "--offset", "1"], cwd=tmp_path, check=True, capture_output=True, timeout=15
            )
            assert json.loads(later.stdout) == {"matches": [], "more": False}
            assert explained.returncode == 0
            payload = json.loads(explained.stdout)
            overlap = payload["matches"][0].pop("overlap")
            assert overlap["missing"] == 0 and overlap["scope"] + overlap["instructions_only"] == 1
            assert payload == json.loads(full.stdout)
        else:
            assert explained.returncode == 2 and not explained.stdout
            assert "--task" in json.loads(explained.stderr)["error"]
        assert json.loads(full.stdout) == {
            "matches": [
                {
                    "entrypoint": skill["entrypoint"],
                    "id": skill["id"],
                    "description": skill["search_description"],
                }
            ],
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


@pytest.mark.parametrize("manual", [False, True])
def test_action_search_in_verified_installation(published_source, tmp_path, manual):
    _maintained_fixture(published_source, historical=True, manual_only=manual)
    name = "references/actions.json"
    rules = published_source / OVERLAY / name
    rules.parent.mkdir()
    raw = b'{"check":["read-code","run-tests"]}\n'
    rules.write_bytes(raw)
    manifest = published_source / package_skills.OVERLAY_MANIFEST
    info = json.loads(manifest.read_bytes())
    info["skills"][0]["package_file_sha256"][name] = hashlib.sha256(raw).hexdigest()
    manifest.write_bytes(package_skills.json_bytes(info))
    _commit_fixture_paths(published_source, [package_skills.OVERLAY_MANIFEST, f"{OVERLAY}/{name}"])
    path = tmp_path / "actions.zip"
    package_skills.export(published_source, [ENTRY["id"]], path, maintained=True, library=True)
    root = tmp_path / "library with spaces"
    package_skills.extract(path, root)
    package_skills.verify(path, installed=root, rebuild_from=published_source)
    assert "--can" in (root / library_layout.ROUTER).read_text(encoding="utf-8")
    guide = (root / "README.md").read_text(encoding="utf-8")
    assert "--can" in guide and "unavailable_reason" in guide

    def query(*args):
        return json.loads(
            subprocess.check_output(
                [sys.executable, "-I", "-B", str(root / "library/find"), *args], cwd=tmp_path, timeout=15
            )
        )

    assert query("--id", ENTRY["id"])["matches"]
    assert "--requirements" in guide and "--require-scope" in guide
    assert not query("--task", "maintained", "--require-scope", "unrelated")["matches"]
    inspected = query("--id", ENTRY["id"], "--requirements", "--can", "read-code")
    assert inspected["matches"][0]["requirements"] == {
        "manual_only": manual,
        "topics": [],
        "required_actions": {"check": ["read-code", "run-tests"]},
        "missing_actions": {"check": ["run-tests"]},
    }
    assert query("--task", "maintained")["matches"]
    limited = query("--task", "maintained", "--can", "read-code")
    assert not limited["matches"]
    limited_args = ("--task", "maintained", "--can", "read-code", "--recommend")
    blocked = query(*limited_args)
    assert blocked == {**limited, "decision": "unavailable"}
    assert query(*limited_args, "--explain") == {
        **blocked,
        "unavailable_reason": "manual_only" if manual else "missing_actions",
    }
    args = ("--task", "maintained", "--can", "read-code", "--can", "run-tests")
    complete = query(*args)
    expected = {**complete, "decision": "unavailable" if manual else "candidate"}
    assert query(*args, "--recommend") == expected
    assert query(*args, "--recommend", "--limit", "1") == expected
    if manual:
        assert complete["availability"]["manual_only"] == 1 and not complete["matches"]
    else:
        assert limited["availability"]["missing_actions"] == 1
        assert complete["matches"][0]["procedures"] == ["check"]


@pytest.mark.parametrize(
    ("build", "instructions", "unsupported"),
    [
        (library_layout._VARIED_SEARCH, library_layout.VARIED_INSTRUCTIONS, "--can"),
        (library_layout._ACTIONS_SEARCH, library_layout.ACTIONS_INSTRUCTIONS, "--recommend"),
        (library_layout._RECOMMEND_SEARCH, library_layout.RECOMMEND_INSTRUCTIONS, "no_topic"),
        (library_layout._TOPICS_SEARCH, library_layout.RECOMMEND_INSTRUCTIONS, "combination of words"),
        (library_layout._GROUPS_SEARCH, library_layout.RECOMMEND_INSTRUCTIONS, "--also"),
        (library_layout._BATCH_SEARCH, library_layout.BATCH_INSTRUCTIONS, "unavailable_reason"),
        (library_layout._REASONS_SEARCH, library_layout.BATCH_INSTRUCTIONS, "--can read-prompt"),
        (library_layout._PROMPT_SEARCH, library_layout.BATCH_INSTRUCTIONS, "--requirements"),
        (library_layout._REQUIREMENTS_SEARCH, library_layout.REQUIREMENTS_INSTRUCTIONS, "--require-scope"),
    ],
)
def test_previous_library_retains_its_search_instructions(
    published_source, tmp_path, monkeypatch, build, instructions, unsupported
):
    launcher = "tools/_installed_search.py"
    source = b"# historical launcher fixture\n"
    (published_source / launcher).write_bytes(source)
    _commit_fixture_paths(published_source, [launcher])
    monkeypatch.setitem(build, "library/find/__main__.py", hashlib.sha256(source).hexdigest())
    path = tmp_path / "previous.zip"
    package_skills.export(published_source, None, path, library=True)
    root = tmp_path / "previous"
    package_skills.extract(path, root)
    package_skills.verify(path, installed=root, rebuild_from=published_source)
    assert (root / library_layout.ROUTER).read_bytes() == instructions.encode()
    assert unsupported not in (root / "README.md").read_text(encoding="utf-8")


def test_router_keeps_discovery_paths_within_context_budget():
    router = library_layout.directory([])[library_layout.ROUTER]
    assert len(router) <= 900
    for path in ("docs/agent-tools.md", "docs/benchmark-results.md", "README.md", "library/index.md"):
        assert f"(../../../{path})".encode() in router
    assert b"../../../library/skills/<name>/SKILL.md" in router
    assert b"python -I -B library/find --task" in router
    assert b"--id" in router


@pytest.mark.parametrize(
    ("name", "digest"),
    [
        ("PREVIOUS_FOCUSED_INSTRUCTIONS", "ae77c746fa9255c07bbaacd483e7c880d7cd3c2f4923591096e41a66d09bcb88"),
        ("EXPANDED_INSTRUCTIONS", "826ab89d576014de9f6bbc2ce64e8c91175d4c6946447ded1bde227a794b594b"),
        ("FOCUSED_INSTRUCTIONS", "bcd55e1df2ba5d7a0fc809f4d37a630e165d9ff0e86f174e716fe280fa83d3a1"),
    ],
)
def test_previous_focused_library_rebuilds(published_source, tmp_path, monkeypatch, name, digest):
    legacy = tmp_path / "legacy.zip"
    # Give the fixture its own pinned launcher so verification selects the older help and router.
    launcher = "tools/_installed_search.py"
    source = b"# historical focused launcher fixture\n"
    (published_source / launcher).write_bytes(source)
    _commit_fixture_paths(published_source, [launcher])
    monkeypatch.setitem(library_layout._FOCUSED_SEARCH, "library/find/__main__.py", hashlib.sha256(source).hexdigest())
    instructions = getattr(library_layout, name)
    assert hashlib.sha256(instructions.encode()).hexdigest() == digest
    with monkeypatch.context() as previous:
        previous.setattr(library_layout, "FOCUSED_INSTRUCTIONS", instructions)
        if name == "PREVIOUS_FOCUSED_INSTRUCTIONS":
            previous.setattr(library_layout, "FOCUSED_HELP", library_layout.PREVIOUS_FOCUSED_HELP)
        report = package_skills.export(published_source, None, legacy, library=True)
    assert package_skills.verify(legacy, rebuild_from=published_source) == {**report, "manifest_reproduced": True}
    install = tmp_path / "legacy"
    assert package_skills.extract(legacy, install) == report
    assert (install / library_layout.ROUTER).read_bytes() == instructions.encode()
    assert "--offset" not in (install / "README.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("router", [library_layout.LegacyRouter.PAGED, library_layout.LegacyRouter.PRE_CHOICE])
def test_previous_paged_router_rebuilds_without_changing_instructions(published_source, tmp_path, monkeypatch, router):
    path = tmp_path / "previous.zip"
    launcher = "tools/_installed_search.py"
    source = b"# historical paged launcher fixture\n"
    (published_source / launcher).write_bytes(source)
    _commit_fixture_paths(published_source, [launcher])
    monkeypatch.setitem(library_layout._PAGED_SEARCH, "library/find/__main__.py", hashlib.sha256(source).hexdigest())
    with monkeypatch.context() as previous:
        previous.setattr(library_layout, "INSTRUCTIONS", router.value)
        report = package_skills.export(published_source, None, path, library=True)
    assert package_skills.verify(path, rebuild_from=published_source) == {**report, "manifest_reproduced": True}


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
    tree = package_skills.git_bytes(published_source, "write-tree").decode().strip()
    with pytest.raises(ValueError, match="required package input"):
        package_skills.preflight(published_source, tree, [ENTRY["id"]], layout="library" if library else "direct")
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
    tree = package_skills.git_bytes(published_source, "write-tree").decode().strip()
    summary = package_skills.preflight(published_source, tree, [ENTRY["id"]], layout="library" if library else "direct")
    assert summary["checkout_targets"] == 1
    with zipfile.ZipFile(output) as archive:
        manifest = json.loads(archive.read(package_skills.MANIFEST))
        assert summary["uncompressed_bytes"] == sum(entry.file_size for entry in archive.infolist())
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


@pytest.mark.parametrize("library", [False, True])
def test_missing_link_rejected_even_with_matching_package_hashes(published_source, tmp_path, library):
    item = _maintained_fixture(published_source)
    name = f"{OVERLAY}/references/start.md"
    source = b"[run][tool]\n\n[tool]: ../scripts/Run.sh?mode=demo#start\n"
    document = published_source / name
    document.parent.mkdir(exist_ok=True)
    document.write_bytes(source)
    item["package_file_sha256"]["references/start.md"] = package_skills.build_catalog.sha256_normalized_bytes(source)
    (published_source / package_skills.OVERLAY_MANIFEST).write_bytes(
        package_skills.json_bytes({"manifest_version": 1, "skills": [item]})
    )
    _commit_fixture_paths(published_source, [name, package_skills.OVERLAY_MANIFEST])
    tree = package_skills.git_bytes(published_source, "write-tree").decode().strip()
    output = tmp_path / "broken.zip"
    with pytest.raises(ValueError, match=r"references/start.md.*scripts/Run.sh"):
        package_skills.preflight(published_source, tree, [ENTRY["id"]], layout="library" if library else "direct")
    with pytest.raises(ValueError, match=r"references/start.md.*scripts/Run.sh"):
        package_skills.export(published_source, [ENTRY["id"]], output, library=library, maintained=True)
    assert not output.exists()


@pytest.mark.parametrize("target", ["missing.md", "images/Logo.svg", "images/missing%20file.svg"])
def test_archive_checks_links_without_checkout_copies(tmp_path, target):
    name = f"{OVERLAY}/SKILL.md"
    image = f"{OVERLAY}/images/logo.svg"
    with zipfile.ZipFile(tmp_path / "links.zip", "w") as archive:
        archive.writestr(image, b"")
        archive.writestr(name, f"![diagram]({target})")
        with pytest.raises(ValueError, match="Missing package link"):
            package_skills.citations.verify(archive, {name: {}, image: {}}, {OVERLAY}, "a" * 40, copies=False)


def test_link_inventory_handles_directories_escaped_names_and_html():
    available = package_skills.citations.destinations([f"{OVERLAY}/images/one two.svg"])
    data = b"[all](images/) ![one](images/one%20two.svg?q#image) `[example](missing.md)`"
    assert package_skills.citations.render(OVERLAY, OVERLAY + "/SKILL.md", data, "a" * 40, available) == (data, set())
    with pytest.raises(ValueError, match="Missing package link"):
        package_skills.citations.render(OVERLAY, OVERLAY + "/SKILL.md", b'<img src="absent.svg">', "a" * 40, available)


def test_checkout_citations_leave_code_policy_and_remote_links_alone():
    safe = (
        b"[policy](../../../../docs/agent-tools.md)\n[site](https://example.org)\n`[sample](../../../../docs/file.md)`"
    )
    assert package_skills.citations.render(OVERLAY, OVERLAY + "/SKILL.md", safe, "a" * 40, set()) == (safe, set())
    for ambiguous in (
        b"[doc](../../../../docs/file.md)\n" + safe,
        b"[doc][id]\n\n[id]: ../../../../docs/file.md",
        b"[doc][id]\n\n[id]: ../../../../docs/file.md\n\n" + safe,
        b"[doc](../../../../unrelated/file.txt)",
    ):
        with pytest.raises(ValueError, match="citation"):
            package_skills.citations.render(OVERLAY, OVERLAY + "/SKILL.md", ambiguous, "a" * 40, set())


def test_tree_lookup_keeps_preview_and_export_identities_separate(published_source, monkeypatch, capsys, tmp_path):
    _maintained_fixture(published_source)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    git = package_skills.git_bytes
    tree = git(published_source, "write-tree").decode().strip()
    commit = git(published_source, "rev-parse", "HEAD").decode().strip()
    manifest = "data/improved_skills_manifest.json"
    changed = json.loads((published_source / manifest).read_bytes())
    del changed["skills"][0]["original_raw_sha256"]
    (published_source / manifest).write_bytes(package_skills.json_bytes(changed))
    git(published_source, "-c", "core.autocrlf=false", "add", "--", manifest)
    invalid = git(published_source, "write-tree").decode().strip()
    assert tree != invalid
    assert package_skills.main(["find", "--tree", tree, "--maintained", "--task", "fixture"]) == 0
    page = json.loads(capsys.readouterr().out)
    assert page["collection_tree"] == tree and "collection_commit" not in page
    assert page["matches"][0]["id"] == ENTRY["id"]
    metadata = package_skills.find(published_source, ENTRY["id"], tree=tree)
    assert metadata["collection_tree"] == tree and "collection_commit" not in metadata
    assert metadata["matches"] == package_skills.find(published_source, ENTRY["id"])["matches"]
    with pytest.raises(ValueError, match="original_raw_sha256"):
        package_skills.find(published_source, ENTRY["id"], tree=invalid)
    for wrong in ("", "HEAD", tree[:12], commit):
        with pytest.raises(ValueError, match="tree ID"):
            package_skills.find(published_source, ENTRY["id"], tree=wrong)
    destination = tmp_path / "unpublished.zip"
    assert (
        package_skills.main(
            ["export", "--expect-commit", tree, "--skill", ENTRY["id"], "--maintained", "--output", str(destination)]
        )
        == 1
    )
    assert not destination.exists()


def test_shipped_compatibility_notes_match_the_catalog_and_published_evidence():
    """Catch stale evidence even when its skill never appears on a test search page."""
    root = package_skills.ROOT
    entries = package_skills.strict_json((root / "data/skills_catalog.json").read_bytes())
    mirrors = {row["id"]: row["skill_dir_sha256"] for row in entries}
    notes = package_skills.strict_json((root / "data/skill_compatibility.json").read_bytes())
    assert isinstance(notes, dict)
    for identity, record in notes.items():
        assert identity in mirrors, identity
        assert record["skill_dir_sha256"] == mirrors[identity], identity
        relative = package_skills.relative_path(record["evidence"])
        assert relative.startswith("artifacts/research/") and relative.endswith(".json"), identity
        assert hashlib.sha256((root / relative).read_bytes()).hexdigest() == record["sha256"], relative


def _compatibility_fixture(root: Path, **overrides: str) -> str:
    _maintained_fixture(root, True)
    evidence = "artifacts/research/fixture/outcomes.json"
    path = root / evidence
    path.parent.mkdir(parents=True)
    path.write_bytes(b'{"rendered": false}\n')
    record = {
        "skill_dir_sha256": ENTRY["skill_dir_sha256"],
        "note": "The quasar renderer rejects the old argument.",
        "evidence": evidence,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        **overrides,
    }
    table = "data/skill_compatibility.json"
    (root / table).write_text(json.dumps({ENTRY["id"]: record}), encoding="utf-8")
    _commit_fixture_paths(root, [evidence, table])
    (root / table).write_text("uncommitted", encoding="utf-8")
    return record["note"]


@pytest.mark.parametrize("library", [False, True])
def test_compatibility_reaches_original_search_and_export_without_affecting_ranking(
    published_source, tmp_path, library
):
    root = published_source
    note = _compatibility_fixture(root)
    (match,) = package_skills.find(root, ENTRY["id"])["matches"]
    assert match["compatibility"] == note
    assert package_skills.find(root, "portable output", task=True)["matches"][0]["compatibility"] == note
    assert "compatibility" not in package_skills.find(root, ENTRY["id"], maintained=True)["matches"][0]
    assert package_skills.find(root, "quasar")["matches"] == []
    archive = tmp_path / "example.zip"
    package_skills.export(root, [ENTRY["id"]], archive, library=library)
    install = tmp_path / "installed"
    package_skills.extract(archive, install)
    manifest = json.loads((install / package_skills.MANIFEST).read_bytes())
    (skill,) = manifest["skills"]
    assert note in (install / skill["entrypoint"]).read_text(encoding="utf-8")
    assert note.encode() not in (install / skill["source_entrypoint"]).read_bytes()
    if library:
        for options in (
            ["--id", ENTRY["id"]],
            ["--task", "portable output", "--details", "--explain"],
            ["--task", "portable output", "--details", "--explain", "--varied", "--distinct"],
        ):
            output = subprocess.check_output([sys.executable, "-I", "-B", "library/find", *options], cwd=install)
            match = json.loads(output)["matches"][0]
            assert match["compatibility"] == note
            if "--distinct" in options:
                assert match["same_instruction_ids"] == []
        assert not package_skills._installed_search.search(install, "quasar", exact=False, limit=1)["matches"]
        for replacement in ("Everything works", None):
            if replacement:
                skill["compatibility"] = replacement
            else:
                del skill["compatibility"]
            (install / package_skills.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
            with pytest.raises(ValueError, match="compatibility"):
                package_skills._installed_search.search(install, ENTRY["id"], exact=True, limit=1)


def test_previous_paged_launcher_stays_verifiable():
    files = {path: {"git_blob": "f" * 40, "sha256": digest} for path, digest in library_layout._PAGED_SEARCH.items()}
    assert library_layout.verify_search_program(files) is library_layout.SearchVersion.PAGED


@pytest.mark.parametrize(
    "change",
    [
        {"skill_dir_sha256": "1" * 64},
        {"sha256": "0" * 64},
        {"note": "first\nsecond"},
        {"note": "x" * 241},
        {"evidence": "data/skills_catalog.json"},
    ],
)
def test_compatibility_requires_matching_source_and_evidence(published_source, change, tmp_path):
    _compatibility_fixture(published_source, **change)
    assert not package_skills.find(published_source, ENTRY["id"], offset=1)["matches"]
    with pytest.raises(ValueError, match="compatibility"):
        package_skills.find(published_source, ENTRY["id"])
    output = tmp_path / "invalid.zip"
    with pytest.raises(ValueError, match="compatibility"):
        package_skills.export(published_source, [ENTRY["id"]], output)
    assert not output.exists()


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
        "description": "Check maintained instructions.",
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


def test_distinct_grouping_preserves_rank_and_provenance():
    matches = [{"id": name, "source_repo": name} for name in ("b", "c", "a", "d", "e")]
    digests = {"a": "x", "b": "x", "c": "y", "d": "x", "e": "z"}
    assert package_skills._distinct_instructions(matches, digests) == [
        {**matches[0], "same_instruction_ids": ["a", "d"]},
        {**matches[1], "same_instruction_ids": []},
        {**matches[4], "same_instruction_ids": []},
    ]
    assert all("same_instruction_ids" not in row for row in matches)


def test_distinct_requires_task_before_reading_sources(tmp_path):
    with pytest.raises(ValueError, match="--distinct requires --task"):
        package_skills.find(tmp_path, "parser", distinct=True)


@pytest.mark.parametrize("maintained", [False, True])
def test_distinct_cli_uses_the_selected_variant(published_source, monkeypatch, capsys, maintained):
    _maintained_fixture(published_source)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    args = ["find", "--task", "fixture" if maintained else "portable"]
    if maintained:
        args.append("--maintained")
    assert package_skills.main(args) == 0
    original = json.loads(capsys.readouterr().out)
    assert package_skills.main([*args, "--distinct"]) == 0
    grouped = json.loads(capsys.readouterr().out)
    assert grouped["total"] == grouped["matched_entries"] == 1
    assert grouped["matches"][0].pop("same_instruction_ids") == []
    del grouped["matched_entries"]
    assert grouped == original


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
@pytest.mark.parametrize("task", [False, True])
def test_compact_lookup_preserves_selection_and_variant_warnings(
    published_source, monkeypatch, capsys, maintained, task
):
    note = _compatibility_fixture(published_source)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    args = ["find", "--limit", "1"]
    if maintained:
        args.append("--maintained")
    if task:
        args.extend(["--task", "--distinct", "fixture" if maintained else "portable"])
    else:
        args.append(ENTRY["id"])
    assert package_skills.main(args) == 0
    full = capsys.readouterr().out
    page = json.loads(full)
    (original,) = page.pop("matches")
    assert package_skills.main([*args, "--compact"]) == 0
    short = capsys.readouterr().out
    assert len(short.splitlines()) == 1
    assert len(short) < len(full)
    compact = json.loads(short)
    (selected,) = compact.pop("matches")
    assert compact == {**page, "variant": "maintained" if maintained else "original"}
    expected = {"id": original["id"], "mirror_risk": original["mirror_risk"]}
    if task:
        expected["same_instruction_ids"] = original["same_instruction_ids"]
    if maintained:
        expected.update(
            install_name="example-maintained",
            description="Check maintained instructions.",
            performance_status="unbenchmarked",
        )
    else:
        expected.update(install_name="example-skill", description=ENTRY["description"], compatibility=note)
    assert selected == expected


@pytest.mark.parametrize(
    "flags,query",
    [
        ([], "example"),
        (["--task", "--varied", "--distinct"], "portable"),
        (["--maintained"], "instructions"),
        (["--maintained", "--task", "--distinct"], "instructions"),
    ],
)
def test_batched_search_shares_one_revision_and_keeps_each_page(published_source, monkeypatch, capsys, flags, query):
    _compatibility_fixture(published_source)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    args = ["find", "--compact", "--limit", "1", *flags, query]
    assert package_skills.main(args) == 0
    page = json.loads(capsys.readouterr().out)
    revision = page.pop("collection_commit")
    assert page["matches"]
    reads = []
    original = package_skills.selected_rows

    def track(*args, **kwargs):
        reads.append(args[1])
        return original(*args, **kwargs)

    monkeypatch.setattr(package_skills, "selected_rows", track)
    assert package_skills.main([*args, "--also", "absentword", "--also", query]) == 0
    batch = json.loads(capsys.readouterr().out)
    assert reads == [revision]
    assert set(batch) == {"collection_commit", "pages"} and batch["collection_commit"] == revision
    first, empty, repeat = batch["pages"]
    assert first == repeat == page
    assert empty["total"] == 0 and empty["matches"] == [] and empty["next_offset"] is None


def test_invalid_batch_fails_before_git_access(tmp_path):
    with pytest.raises(ValueError, match="eight"):
        package_skills.find(tmp_path, "ok", also=("query",) * 8)
    with pytest.raises(ValueError, match="4096"):
        package_skills.find(tmp_path, "ok", task=True, also=("valid", " "))


@pytest.mark.parametrize("args", [[], ["--compact"]])
@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (subprocess.CalledProcessError(128, ["git", "-C", "private-checkout"]), "exited with status 128"),
        (subprocess.TimeoutExpired(["git", "-C", "private-checkout"], 1), "timed out"),
    ],
)
def test_lookup_omits_local_command_arguments_on_git_failure(monkeypatch, capsys, args, error, reason):
    def fail(*_args):
        raise error

    monkeypatch.setattr(package_skills, "git_bytes", fail)
    assert package_skills.main(["find", *args]) == 1
    streams = capsys.readouterr()
    assert not streams.out
    assert reason in streams.err and "private-checkout" not in streams.err


def test_compact_tree_lookup_never_supplies_a_commit_for_export(published_source, monkeypatch, capsys):
    _maintained_fixture(published_source)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=published_source, text=True).strip()
    assert package_skills.main(["find", "--tree", tree, "--compact", "--offset", "1"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "collection_tree": tree,
        "variant": "original",
        "total": 1,
        "next_offset": None,
        "matches": [],
    }


def test_keyword_lookup_uses_the_same_maintained_description_as_task_search(published_source):
    _maintained_fixture(published_source)
    (published_source / OVERLAY / "SKILL.md").write_bytes(b"Unpublished changes")
    assert package_skills.find(published_source, "instructions")["total"] == 0
    keyword = package_skills.find(published_source, "instructions", maintained=True)
    task = package_skills.find(published_source, "instructions", maintained=True, task=True)
    assert keyword["total"] == 1 and keyword["matches"] == task["matches"]
    assert keyword["matches"][0]["description"] == ENTRY["description"]


@pytest.mark.parametrize(("maintained", "task"), [(False, True), (True, True), (True, False)])
def test_instruction_lookup_rejects_source_drift(published_source, maintained, task):
    _maintained_fixture(published_source)
    path = (OVERLAY if maintained else ENTRY["mirrored_path"]) + "/SKILL.md"
    (published_source / path).write_bytes(b"Changed after recording\n")
    _commit_fixture_paths(published_source, [path])
    with pytest.raises(ValueError, match="Instruction digest"):
        package_skills.find(published_source, "test", task=task, maintained=maintained)


@pytest.mark.parametrize("query", ["", "  ", "X" * 4097], ids=["missing", "blank", "overlong"])
def test_invalid_task_stops_before_reading_any_repository(tmp_path, query):
    with pytest.raises(ValueError, match="Task search"):
        package_skills.find(tmp_path, query, task=True)


def test_git_path_batches_preserve_groups_and_count_utf8(monkeypatch):
    monkeypatch.setattr(package_skills, "MAX_GIT_PATH_BYTES", 10)
    assert list(package_skills._path_batches([("a", "b"), ("c",), ("d",)])) == [["a", "b"], ["c", "d"]]
    with pytest.raises(ValueError, match="argument budget"):
        list(package_skills._path_batches([("é" * 4,)]))


@pytest.mark.parametrize(("library", "inline"), [(False, False), (False, True), (True, False)])
def test_recover_verified_source(published_source, tmp_path, monkeypatch, capsys, library, inline):
    import _package_recovery

    item = _maintained_fixture(published_source, historical=True)
    package = tmp_path / "maintained.zip"
    identifier = ENTRY["id"]
    package_skills.export(published_source, [identifier], package, maintained=True, library=library, inline=inline)
    original = (published_source / ORIGINAL).read_bytes()
    expected = b"   " + original.replace(b"\r\n", b"\n").rstrip(b"\n") + b"\n\n"
    record = {
        "source": item["source_url"],
        "catalog_sha256": hashlib.sha256(original).hexdigest(),
        "upstream_sha256": hashlib.sha256(expected).hexdigest(),
        "upstream_git_blob": hashlib.sha1(
            package_skills.git_blob_header(len(expected)) + expected, usedforsecurity=False
        ).hexdigest(),
        "upstream_bytes": len(expected),
        "spaces": [[1, 3, 0]],
        "final_newlines": 2,
    }
    recipes = tmp_path / "reviewed.json"
    monkeypatch.setattr(_package_recovery, "RECORDS", recipes)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    output = tmp_path / "Recovered 例.md"
    args = ["recover", str(package), "--skill", identifier, "--output", str(output)]
    for key in ("source", "catalog_sha256", "upstream_sha256", "upstream_git_blob", "upstream_bytes"):
        recipes.write_bytes(json.dumps({identifier: {**record, key: "different"}}).encode())
        assert package_skills.main(args) == 1
        assert not output.exists()
        assert not list(tmp_path.glob(".skill-recovery-*"))
    recipes.write_bytes(json.dumps({identifier: record}).encode())
    assert package_skills.main([*args[:-1], str(published_source / "copy.md")]) == 1
    assert not (published_source / "copy.md").exists()
    capsys.readouterr()
    assert package_skills.main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["recovery"]["upstream_sha256"] == record["upstream_sha256"]
    assert report["recovery"]["upstream_git_blob"] == record["upstream_git_blob"]
    assert report["sha256"] == hashlib.sha256(package.read_bytes()).hexdigest()
    assert output.read_bytes() == expected
    output.write_bytes(b"existing")
    assert package_skills.main(args) == 1
    assert output.read_bytes() == b"existing"


@pytest.mark.parametrize(
    "change",
    [
        {"spaces": [[True, 1, 0]]},
        {"spaces": [[1, True, 0]]},
        {"spaces": [[1, 0, 0]]},
        {"spaces": [[1, 1, -1]]},
        {"spaces": [[1, 1, 0], [1, 1, 0]]},
        {"spaces": [[2, 1, 0], [1, 1, 0]]},
        {"spaces": [[3, 1, 0]]},
        {"spaces": [[1, 3, 0]]},
        {"spaces": [[1, 1]]},
        {"spaces": {}},
        {"upstream_bytes": True},
        {"upstream_bytes": 10**12},
        {"final_newlines": True},
        {"final_newlines": 3},
        {"spaces": []},
    ],
)
def test_recovery_rejects_ambiguous_or_oversized_edits(change):
    from _package_recovery import _restore

    with pytest.raises(ValueError):
        _restore(b"x\ny\n", {"upstream_bytes": 6, "final_newlines": 1, "spaces": [[1, 1, 1]], **change})


def test_recovery_preserves_non_line_break_bytes():
    from _package_recovery import _restore

    expected = "\talpha\u2028beta\n  Ω\n".encode()
    assert (
        _restore(
            "\talpha\u2028beta\r\nΩ\r\n".encode(),
            {"upstream_bytes": len(expected), "final_newlines": 1, "spaces": [[2, 2, 0]]},
        )
        == expected
    )


def test_recovery_replays_previous_archives_and_rejects_mixed_endings(tmp_path):
    import _package_recovery

    records = json.loads(_package_recovery.RECORDS.read_bytes())
    manifest = json.loads((package_skills.ROOT / package_skills.OVERLAY_MANIFEST).read_bytes())
    previous = {key: row for key, row in records.items() if "previous_crlf_sha256" in row}
    assert len(previous) == 4
    for identifier, record in previous.items():
        item = next(item for item in manifest["skills"] if item["skill_id"] == identifier)
        path = item["original_path"]
        current = (package_skills.ROOT / path).read_bytes()
        historical = current.replace(b"\n", b"\r\n")
        assert hashlib.sha256(historical).hexdigest() == record["previous_crlf_sha256"]
        skill = {"id": identifier, "immutable_source_url": item["source_url"], "source_entrypoint": path}
        with zipfile.ZipFile(tmp_path / "previous.zip", "w") as archive:
            archive.writestr(path, historical)
            result, receipt = _package_recovery.recover(archive, [skill], identifier)
            assert receipt["catalog_sha256"] == record["previous_crlf_sha256"]
            assert hashlib.sha256(result).hexdigest() == record["upstream_sha256"]
        with zipfile.ZipFile(tmp_path / "mixed.zip", "w") as archive:
            archive.writestr(path, historical.replace(b"\r\n", b"\n", 1))
            with pytest.raises(ValueError, match="Preserved source differs"):
                _package_recovery.recover(archive, [skill], identifier)


def test_recovery_records_reproduce_reviewed_files(tmp_path):
    import _package_recovery

    records = json.loads(_package_recovery.RECORDS.read_bytes())
    manifest = json.loads((package_skills.ROOT / package_skills.OVERLAY_MANIFEST).read_bytes())
    items = {item["skill_id"]: item for item in manifest["skills"]}
    assert len(records) == 19
    with zipfile.ZipFile(tmp_path / "sources.zip", "w") as archive:
        for identifier, record in records.items():
            item = items[identifier]
            assert record["catalog_sha256"] == item["original_raw_sha256"]
            path = item["original_path"]
            archive.writestr(path, (package_skills.ROOT / path).read_bytes())
            skill = {"id": identifier, "immutable_source_url": item["source_url"], "source_entrypoint": path}
            result, _ = _package_recovery.recover(archive, [skill], identifier)
            assert len(result) == record["upstream_bytes"]
            assert (
                hashlib.sha1(package_skills.git_blob_header(len(result)) + result, usedforsecurity=False).hexdigest()
                == record["upstream_git_blob"]
            )
            assert package_skills.build_catalog.sha256_normalized_bytes(result) == item["source_file_sha256"]
            if "makefile-generator" in identifier:
                assert result.splitlines()[442].startswith(b"   \t")


@pytest.mark.parametrize("library", [False, True])
def test_tree_discovery_matches_exported_payload_without_claiming_a_commit(
    published_source, tmp_path, monkeypatch, library
):
    import qualify_worker_discovery as discovery

    _maintained_fixture(published_source)
    tree = package_skills.git_bytes(published_source, "rev-parse", "HEAD^{tree}").decode().strip()
    package = tmp_path / "verified.zip"
    ids = [ENTRY["id"]]
    package_skills.export(published_source, ids, package, maintained=True, library=library)
    installed = tmp_path / "installed"
    package_skills.extract(package, installed)
    monkeypatch.setattr(discovery, "ROOT", published_source)
    monkeypatch.setattr(package_skills.zipfile, "ZipFile", lambda *_a, **_kw: pytest.fail("unexpected ZIP"))
    preview = tmp_path / "preview"
    source = discovery.TreePreview(tree, tuple(ids), library)
    result = discovery.prepare_layout(source, preview)
    assert result["collection_tree"] == tree and "collection_commit" not in result
    check = package_skills.preflight(published_source, tree, ids, layout="library" if library else "direct")
    assert check["manifest_sha256"] == result["manifest_sha256"]
    assert check["preview_uncompressed_bytes"] == result["uncompressed_bytes"]
    assert check["manifest_sha256"] == hashlib.sha256((preview / package_skills.MANIFEST).read_bytes()).hexdigest()
    assert discovery.report(result, b"worker", {})["scope"] == "offline_tree_discovery"
    expected = json.loads((installed / package_skills.MANIFEST).read_bytes())
    del expected["collection_commit"]
    expected["collection_tree"] = tree
    assert json.loads((preview / package_skills.MANIFEST).read_bytes()) == expected
    for name in expected["files"]:
        assert (installed / name).read_bytes() == (preview / name).read_bytes()


def test_layout_digest_detects_equal_size_generator_drift(published_source, monkeypatch):
    _maintained_fixture(published_source)
    tree = package_skills.git_bytes(published_source, "rev-parse", "HEAD^{tree}").decode().strip()
    ids = [ENTRY["id"]]
    original = package_skills.preflight(published_source, tree, ids, layout="direct")
    assert package_skills.preflight(published_source, tree, ids, layout="direct") == original
    monkeypatch.setattr(package_skills, "PACKAGE_SETUP", package_skills.PACKAGE_SETUP.swapcase())
    changed = package_skills.preflight(published_source, tree, ids, layout="direct")
    assert original.pop("manifest_sha256") != changed.pop("manifest_sha256")
    assert original == changed


def test_tree_discovery_rejects_changed_staged_manifest(published_source, tmp_path, monkeypatch):
    import qualify_worker_discovery as discovery

    _maintained_fixture(published_source)
    tree = package_skills.git_bytes(published_source, "rev-parse", "HEAD^{tree}").decode().strip()
    monkeypatch.setattr(discovery, "ROOT", published_source)
    render = package_skills._render_layout
    destination = tmp_path / "preview"

    def changed(*args, **kwargs):
        summary = render(*args, **kwargs)
        path = destination / package_skills.MANIFEST
        path.write_bytes(path.read_bytes()[:-1] + b" ")
        return summary

    monkeypatch.setattr(package_skills, "_render_layout", changed)
    with pytest.raises(ValueError, match="manifest differs"):
        discovery.prepare_layout(discovery.TreePreview(tree, (ENTRY["id"],), False), destination)


def test_tree_discovery_rejects_commit_and_duplicate_selection(published_source, tmp_path, monkeypatch):
    import qualify_worker_discovery as discovery

    monkeypatch.setattr(discovery, "ROOT", published_source)
    commit = package_skills.git_bytes(published_source, "rev-parse", "HEAD").decode().strip()
    ids = (ENTRY["id"],)
    with pytest.raises(ValueError, match="tree"):
        discovery.prepare_layout(discovery.TreePreview(commit, ids, False), tmp_path / "commit")
    with pytest.raises(ValueError, match="distinct"):
        discovery.prepare_layout(discovery.TreePreview(commit, ids + ids, False), tmp_path / "duplicate")


def test_varied_requires_task_before_reading_sources(tmp_path):
    with pytest.raises(ValueError, match="--varied requires --task"):
        package_skills.find(tmp_path, "parser", varied=True)


@pytest.mark.parametrize("maintained", [False, True])
def test_varied_cli_preserves_single_match_and_grouping(published_source, monkeypatch, capsys, maintained):
    _maintained_fixture(published_source)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    args = ["find", "--task", "fixture" if maintained else "portable", "--distinct"]
    if maintained:
        args.append("--maintained")
    assert package_skills.main(args) == 0
    original = json.loads(capsys.readouterr().out)
    assert package_skills.main([*args, "--varied"]) == 0
    alternate = json.loads(capsys.readouterr().out)
    assert alternate.pop("varied") is True
    assert alternate == original


def test_distinct_uses_exact_git_bytes_even_if_the_source_digest_is_normalized(published_source):
    _maintained_fixture(published_source)
    catalog = "data/skills_catalog.json"
    lock = "data/source_lock.json"
    audit = "data/skill_risk_audit.json"

    def read(name):
        return json.loads((published_source / name).read_bytes())

    entries, sources, reports = read(catalog), read(lock), read(audit)
    first = entries[0]
    raw = package_skills.git_bytes(published_source, "show", f"HEAD:{first['mirrored_path']}/SKILL.md")
    paths = [catalog, lock, audit]
    for key, data in [("copy", raw), ("padded", raw + b"\n")]:
        assert package_skills.build_catalog.sha256_normalized_bytes(data) == first["skill_file_sha256"]
        folder = first["mirrored_path"].rsplit("/", 1)[0] + "/" + key
        entry = dict(first, id=key, install_name=key, mirrored_path=folder, source_path=f"skills/{key}/SKILL.md")
        entries.append(entry)
        sources["sources"][0]["skills"].append(entry)
        reports["skills"].append(package_skills.audit_record(entry, []))
        paths.append(folder + "/SKILL.md")
        target = published_source / paths[-1]
        target.parent.mkdir()
        target.write_bytes(data)
    for path, obj in [(catalog, entries), (lock, sources), (audit, reports)]:
        (published_source / path).write_bytes(package_skills.json_bytes(obj))
    _commit_fixture_paths(published_source, paths)
    page = package_skills.find(published_source, "portable", task=True, distinct=True, limit=1)
    assert (page["matched_entries"], page["total"], page["next_offset"]) == (3, 2, 1)
    assert page["matches"][0]["id"] == "copy"
    assert page["matches"][0]["same_instruction_ids"] == [first["id"]]
    second = package_skills.find(published_source, "portable", task=True, distinct=True, offset=1)
    assert second["matches"][0]["id"] == "padded"
    assert second["matches"][0]["same_instruction_ids"] == []
    explained = package_skills.find(published_source, "portable", task=True, distinct=True, offset=1, explain=True)
    assert explained["matches"][0].pop("overlap") == {"scope": 1, "instructions_only": 0, "missing": 0}
    assert explained == second


def test_explain_requires_task_before_reading_sources(tmp_path):
    with pytest.raises(ValueError, match="--explain requires --task"):
        package_skills.find(tmp_path, "instructions", explain=True)


@pytest.mark.parametrize("maintained", [False, True])
def test_explain_keeps_overlap_local_to_each_query_and_selected_page(published_source, monkeypatch, capsys, maintained):
    _compatibility_fixture(published_source)
    monkeypatch.setattr(package_skills, "ROOT", published_source)
    heading, body = ("maintained", "fixture") if maintained else ("portable", "name")
    args = ["find", "--task", "--varied", "--compact", "--also", body, "--also", "absentword", "--also", heading]
    if maintained:
        args.append("--maintained")
    args.append(f"{heading} {heading} absentword {body}")
    assert package_skills.main(args) == 0
    reference = json.loads(capsys.readouterr().out)
    assert package_skills.main([*args, "--explain"]) == 0
    batch = json.loads(capsys.readouterr().out)
    first, second, empty, fourth = [page["matches"] for page in batch["pages"]]
    assert not empty
    assert first[0].pop("overlap") == {"scope": 1, "instructions_only": 1, "missing": 1}
    assert second[0].pop("overlap") == {"scope": 0, "instructions_only": 1, "missing": 0}
    assert fourth[0].pop("overlap") == {"scope": 1, "instructions_only": 0, "missing": 0}
    assert batch == reference
    assert package_skills.main([*args, "--explain", "--distinct", "--offset", "1"]) == 0
    assert all(not page["matches"] for page in json.loads(capsys.readouterr().out)["pages"])


def test_lookup_shares_metadata_and_validates_frontmatter_without_rendering(published_source, monkeypatch):
    item = _maintained_fixture(published_source)
    calls = []
    original = package_skills.snapshot

    def observe(root, revision, *paths, **kwargs):
        calls.append((revision, paths))
        yield from original(root, revision, *paths, **kwargs)

    def unexpected_render(*args, **kwargs):
        pytest.fail("Discovery does not need to render a wrapper")

    monkeypatch.setattr(package_skills, "snapshot", observe)
    monkeypatch.setattr(package_skills, "_maintained_wrapper", unexpected_render)
    page = package_skills.find(published_source, "fixture", also=("instructions",), task=True, maintained=True)
    revision = page["collection_commit"]
    source = f"{OVERLAY}/SKILL.md"
    (meta_revision, metadata), inputs = calls
    assert meta_revision == revision and inputs == (revision, (source,))
    assert set(metadata) == {
        "data/skills_catalog.json",
        "data/source_lock.json",
        "data/skill_risk_audit.json",
        package_skills.OVERLAY_MANIFEST,
    }

    path = published_source / source
    data = path.read_bytes().replace(b"license: MIT", b"license: BSD")
    path.write_bytes(data)
    item["overlay_sha256"] = item["package_file_sha256"]["SKILL.md"] = hashlib.sha256(data).hexdigest()
    manifest = package_skills.OVERLAY_MANIFEST
    (published_source / manifest).write_bytes(package_skills.json_bytes({"manifest_version": 1, "skills": [item]}))
    _commit_fixture_paths(published_source, [source, manifest])
    with pytest.raises(ValueError, match="license differs"):
        package_skills.find(published_source, "fixture", task=True, maintained=True)


def test_lookup_rejects_directory_instead_of_metadata(published_source):
    _maintained_fixture(published_source)
    name = "data/skill_risk_audit.json"
    target = published_source / name
    raw = target.read_bytes()
    target.unlink()
    target.mkdir()
    (target / "nested").write_bytes(raw)
    _commit_fixture_paths(published_source, [name])
    with pytest.raises(ValueError, match="regular files"):
        package_skills.find(published_source, "portable")
