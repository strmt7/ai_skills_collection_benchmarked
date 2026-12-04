"""Whole-output publication preserves originals across late failures."""

from __future__ import annotations

import hashlib
import json
import shutil
import stat
from pathlib import Path
from types import SimpleNamespace

import _catalog_publication as publication
import build_catalog as catalog
import pytest


@pytest.fixture
def transaction(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    original = {"data/catalog.json": "old metadata", "included/skills/SKILL.md": "old skill"}
    for relative, text in original.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs/unrelated.md").write_text("keep unrelated", encoding="utf-8")
    legacy = root / "included/priority"
    legacy.mkdir()
    (legacy / "legacy.txt").write_text("retain retired content", encoding="utf-8")

    def build(staged):
        for relative, text in {
            "data/catalog.json": "new metadata",
            "included/skills/SKILL.md": "new skill",
            "docs/generated.md": "new document",
        }.items():
            path = staged / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    outputs = ("data/catalog.json", "included/skills", "docs/generated.md", "included/priority")
    staged, journal = publication.prepare(root, outputs, build)
    return root, staged, journal, original


def assert_originals(root, original):
    for relative, text in original.items():
        assert (root / relative).read_text(encoding="utf-8") == text
    assert not (root / "docs/generated.md").exists()
    assert (root / "docs/unrelated.md").read_text(encoding="utf-8") == "keep unrelated"
    assert (root / "included/priority/legacy.txt").read_text(encoding="utf-8") == "retain retired content"


def test_complete_publication_retains_previous_outputs_and_unrelated_files(transaction):
    root, staged, journal, original = transaction
    publication.publish(root, staged, journal)
    assert (root / "data/catalog.json").read_text() == "new metadata"
    assert (root / "included/skills/SKILL.md").read_text() == "new skill"
    assert (root / "docs/generated.md").read_text() == "new document"
    assert not (root / "included/priority").exists()
    for relative, text in original.items():
        assert (staged / "previous" / relative).read_text() == text
    assert (staged / "previous/included/priority/legacy.txt").read_text() == "retain retired content"
    assert (root / "docs/unrelated.md").read_text() == "keep unrelated"
    assert json.loads((staged / "journal.json").read_text())["status"] == "published"
    assert not (root / ".venv/generation-staging/publication.lock").exists()


@pytest.mark.parametrize("failure", ["data/catalog.json", "included/skills", "docs/generated.md"])
def test_rename_failure_restores_metadata_mirrors_and_new_outputs(transaction, monkeypatch, failure):
    root, staged, journal, original = transaction
    rename = Path.rename

    def fail(path, target):
        if path == staged / "generated" / failure:
            raise OSError("injected replacement failure")
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", fail)
    with pytest.raises(OSError, match="injected replacement"):
        publication.publish(root, staged, journal)
    assert_originals(root, original)
    assert journal["status"] == "rolled_back"
    assert not (root / ".venv/generation-staging/publication.lock").exists()


def test_journal_write_failure_after_rename_still_restores_originals(transaction, monkeypatch):
    root, staged, journal, original = transaction
    write = publication.write_journal
    failed = False

    def fail(transaction, state):
        nonlocal failed
        if not failed and any(operation["installed"] for operation in state["operations"]):
            failed = True
            raise OSError("injected journal failure")
        write(transaction, state)

    monkeypatch.setattr(publication, "write_journal", fail)
    with pytest.raises(OSError, match="injected journal failure"):
        publication.publish(root, staged, journal)
    assert_originals(root, original)
    assert journal["status"] == "rolled_back"


def test_rollback_failure_preserves_lock_and_both_recovery_versions(transaction, monkeypatch):
    root, staged, journal, _ = transaction
    rename = Path.rename

    def fail(path, target):
        if path == staged / "generated/included/skills" or path == root / "data/catalog.json":
            # The first metadata backup must work; fail moving the installed
            # metadata back only after the later mirror replacement has failed.
            if path == root / "data/catalog.json" and not (staged / "previous/data/catalog.json").exists():
                return rename(path, target)
            raise OSError("injected rollback failure")
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", fail)
    with pytest.raises(RuntimeError, match="rollback failed"):
        publication.publish(root, staged, journal)
    assert journal["status"] == "rollback_failed"
    assert (root / ".venv/generation-staging/publication.lock").is_file()
    assert (staged / "previous/data/catalog.json").read_text() == "old metadata"
    assert (root / "data/catalog.json").read_text() == "new metadata"
    assert (root / "included/skills/SKILL.md").read_text() == "old skill"


@pytest.mark.parametrize("location", ["target", "stage"])
def test_modifications_before_publication_are_rejected(transaction, location):
    root, staged, journal, original = transaction
    path = (root if location == "target" else staged / "generated") / "data/catalog.json"
    path.write_text("concurrent edit", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        publication.publish(root, staged, journal)
    assert (root / "included/skills/SKILL.md").read_text() == original["included/skills/SKILL.md"]
    assert not (root / "docs/generated.md").exists()


@pytest.mark.parametrize("change", ["persisted", "caller", "missing", "oversized", "wrong-version-type"])
def test_publish_requires_the_recoverable_prepared_journal(transaction, change: str) -> None:
    root, staged, journal, original = transaction
    path = staged / "journal.json"
    before = path.read_bytes()
    error: type[Exception] = ValueError
    diagnostic = "prepared catalog publication journal changed"
    if change == "persisted":
        edited = json.loads(before)
        edited["outputs"][0]["original"] = None
        path.write_text(json.dumps(edited), encoding="utf-8")
    elif change == "caller":
        journal["operations"] = [{"path": "data/catalog.json", "backed_up": False, "installed": False}]
        diagnostic = "journal is not a prepared transaction"
    elif change == "missing":
        path.unlink()
        error, diagnostic = FileNotFoundError, "journal.json"
    elif change == "oversized":
        limit = 1024**2
        path.write_bytes(before + b" " * (limit + 1 - len(before)))
        diagnostic = "journal exceeds the byte budget"
    else:
        edited = json.loads(before)
        edited["schema_version"] = 2.0
        path.write_text(json.dumps(edited), encoding="utf-8")
        diagnostic = "recovery requires a version-2 journal"
    retained = path.read_bytes() if path.exists() else None
    with pytest.raises(error, match=diagnostic):
        publication.publish(root, staged, journal)
    assert_originals(root, original)
    assert not (root / ".venv/generation-staging/publication.lock").exists()
    assert (path.read_bytes() if path.exists() else None) == retained
    assert (staged / "generated/data/catalog.json").read_text(encoding="utf-8") == "new metadata"


def test_existing_publisher_lock_is_respected(transaction):
    root, staged, journal, original = transaction
    lock = root / ".venv/generation-staging/publication.lock"
    lock.write_text("other publisher", encoding="utf-8")
    with pytest.raises(FileExistsError):
        publication.publish(root, staged, journal)
    assert_originals(root, original)
    assert lock.read_text() == "other publisher"


def test_check_detects_all_different_outputs_without_replacing_them(transaction):
    root, staged, journal, original = transaction
    assert publication.differences(root, staged, journal) == [item["path"] for item in journal["outputs"]]
    assert_originals(root, original)


def test_discard_prepared_enforces_journal_byte_budget(transaction):
    root, staged, _, original = transaction
    journal = staged / "journal.json"
    raw = journal.read_bytes()
    limit = 1024**2
    padded = raw + b" " * (limit + 1 - len(raw))
    journal.write_bytes(padded)

    with pytest.raises(ValueError, match="journal exceeds the byte budget"):
        publication.discard_prepared(root, staged)

    assert journal.read_bytes() == padded
    assert_originals(root, original)
    journal.write_bytes(padded[:-1])
    publication.discard_prepared(root, staged)
    assert not staged.exists()
    assert_originals(root, original)


def test_signature_rejects_dangling_links_instead_of_reporting_missing(tmp_path):
    missing = tmp_path / "missing"
    assert publication.signature(missing) is None
    dangling = tmp_path / "dangling"
    try:
        dangling.symlink_to(missing)
    except (NotImplementedError, OSError):
        pytest.skip("symlinks are unavailable on this host")
    with pytest.raises(ValueError, match="linked generated resource"):
        publication.signature(dangling)


def test_signature_rejects_root_reparse_directory_before_traversal(tmp_path, monkeypatch):
    metadata = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
    with monkeypatch.context() as patch:
        patch.setattr(Path, "lstat", lambda _path: metadata)
        patch.setattr(publication.os, "walk", lambda *_args, **_kwargs: pytest.fail("linked root was traversed"))
        with pytest.raises(ValueError, match="linked generated resource"):
            publication.signature(tmp_path)


@pytest.mark.parametrize(
    "outputs",
    [
        (),
        ("same", "same"),
        ("directory", "directory/child"),
        ("../outside",),
        ("/outside",),
        ("a/../b",),
        ("a\\b",),
        ("a:stream",),
    ],
)
def test_invalid_output_paths_rejected_before_build(tmp_path, outputs):
    called = []
    with pytest.raises(ValueError):
        publication.prepare(tmp_path, outputs, lambda path: called.append(path))
    assert called == []
    assert not (tmp_path / ".venv").exists()


def test_failed_generation_leaves_all_original_outputs_untouched(transaction):
    root, _, _, original = transaction

    def fail(staged):
        (staged / "partial.txt").write_text("partial")
        raise OSError("late generation failure")

    with pytest.raises(OSError, match="late generation"):
        publication.prepare(root, ("data/catalog.json", "included/skills"), fail)
    assert_originals(root, original)


def test_undeclared_generated_file_rejected(transaction):
    root, _, _, original = transaction

    def build(staged):
        (staged / "extra").write_text("extra")

    with pytest.raises(ValueError, match="undeclared"):
        publication.prepare(root, ("data/catalog.json",), build)
    assert_originals(root, original)


@pytest.mark.parametrize("scoped", [False, True])
def test_recovery_cli_uses_observed_versions_after_an_unrecorded_move(transaction, monkeypatch, capsys, scoped):
    root, staged, journal, original = transaction
    relative = "data/catalog.json"
    journal["status"] = "publishing"
    journal["operations"] = [{"path": relative, "backed_up": False, "installed": False}]
    publication.write_journal(staged, journal)
    backup = staged / "previous" / relative
    backup.parent.mkdir(parents=True)
    (root / relative).rename(backup)
    lock = staged.parent / "publication.lock"
    lock.write_text(str(staged), encoding="utf-8")

    monkeypatch.setattr(catalog, "ROOT", root)
    outputs = tuple(row["path"] for row in journal["outputs"])
    arguments = ["--recover-publication", "--json"]
    if scoped:
        reversed_scope = [item for path in reversed(outputs) for item in ("--recover-output", path)]
        assert catalog.main([*arguments, *reversed_scope]) == 2
        assert json.loads(capsys.readouterr().out)["errors"] == ["catalog recovery output identities differ"]
        assert lock.exists() and not (root / relative).exists()
        arguments.extend(item for path in outputs for item in ("--recover-output", path))
    else:
        monkeypatch.setattr(catalog, "GENERATED_OUTPUTS", outputs)
    assert catalog.main(arguments) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] and result["status"] == "rolled_back"
    assert_originals(root, original)
    assert not lock.exists()


def test_recovery_clears_owned_incomplete_generation_without_touching_targets(transaction):
    root, staged, journal, original = transaction
    incomplete = staged.parent / "build-in-progress-v2/generated"
    incomplete.mkdir(parents=True)
    (incomplete / "partial.txt").write_bytes(b"abandoned generated file")

    result = publication.recover(root, tuple(row["path"] for row in journal["outputs"]))
    assert result["status"] == "none" and result["partial_build_removed"] is True
    assert_originals(root, original)
    assert not incomplete.parent.exists() and staged.is_dir()


def test_recovery_preserves_legacy_journal_without_a_writer_guard(transaction):
    root, staged, journal, original = transaction
    journal["schema_version"] = 1
    publication.write_journal(staged, journal)
    lock = staged.parent / "publication.lock"
    lock.write_text(str(staged), encoding="utf-8")
    with pytest.raises(ValueError, match="version-2"):
        publication.recover(root, tuple(row["path"] for row in journal["outputs"]))
    assert lock.exists() and json.loads((staged / "journal.json").read_bytes())["schema_version"] == 1
    assert_originals(root, original)


def test_unreadable_directory_is_not_treated_as_an_empty_tree(tmp_path, monkeypatch):
    def fail(path, *, onerror, followlinks):
        onerror(PermissionError("unreadable directory"))
        yield str(path), [], []

    monkeypatch.setattr(publication.os, "walk", fail)
    with pytest.raises(PermissionError, match="unreadable"):
        publication.signature(tmp_path)


@pytest.fixture
def complete_generator(tmp_path, monkeypatch):
    root, sources = tmp_path / "workspace", tmp_path / "sources"
    root.mkdir()
    source = sources / "fixture/skills/example"
    source.mkdir(parents=True)
    (source / "SKILL.md").write_text(
        "---\nname: example\ndescription: A fixture workflow.\n---\n# Workflow\n", encoding="utf-8"
    )
    (root / "data").mkdir()
    (root / "data/source_lock.json").write_text('{"generated_on": "2026-04-17"}', encoding="utf-8")
    (root / "README.md").write_text("previous README", encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs/installation.md").write_text("maintained installation gates", encoding="utf-8")
    monkeypatch.setattr(catalog, "ROOT", root)
    monkeypatch.setattr(catalog, "SOURCE_ROOT", sources)
    monkeypatch.setattr(
        catalog,
        "SOURCES",
        [
            {
                "repo": "fixture/example",
                "dir": "fixture",
                "tier": "reference",
                "group": "fixture sources",
                "policy": "fixture snapshot",
            }
        ],
    )

    def git(path, *args):
        if args == ("rev-parse", "--show-toplevel"):
            return str(path.resolve())
        if args[0] == "status":
            return ""
        if args[0] == "config":
            repo = "other" if path.name == "other" else "example"
            return f"https://github.com/fixture/{repo}.git"
        return "b" * 40 if args[-1] == "HEAD^{tree}" else "a" * 40

    monkeypatch.setattr(catalog, "run_git", git)
    monkeypatch.setattr(catalog, "git_latest_commit_epoch_for", lambda root, paths: 1790960401)
    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    return root, sources


def test_generation_is_portable_across_source_roots(complete_generator, monkeypatch, capsys):
    root, sources = complete_generator
    monkeypatch.setenv("AI_SKILL_SOURCE_ROOT", str(root / "unavailable"))
    assert catalog.main(["--source-root", str(sources), "--json"]) == 0
    capsys.readouterr()
    lock = (root / "data/source_lock.json").read_bytes()
    relocated = sources.parent / "other checkout root"
    shutil.copytree(sources, relocated)
    (relocated / "unrelated").mkdir()
    original_git = catalog.run_git

    def git(path, *args):
        if args[0] == "config":
            return "git@github.com:fixture/example.git"
        return original_git(path, *args)

    monkeypatch.setattr(catalog, "run_git", git)
    monkeypatch.setenv("AI_SKILL_SOURCE_ROOT", str(relocated))
    assert catalog.main(["--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["different_outputs"] == []
    assert (root / "data/source_lock.json").read_bytes() == lock


def test_generator_complete_roundtrip_and_freshness(complete_generator, monkeypatch, capsys):
    root, sources = complete_generator
    monkeypatch.delenv("AI_SKILL_SOURCE_ROOT", raising=False)
    assert catalog.main(["--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["skills"] == 1
    assert (root / "docs/installation.md").read_text() == "maintained installation gates"
    assert (root / "README.md").read_text() == "previous README"
    assert json.loads((root / "data/source_lock.json").read_text())["generated_on"] == "2026-04-17"
    assert root == catalog.ROOT and sources == catalog.SOURCE_ROOT
    before = {relative: publication.signature(root / relative) for relative in catalog.GENERATED_OUTPUTS}
    assert catalog.main(["--source-root", str(sources), "--check", "--json"]) == 0
    check = json.loads(capsys.readouterr().out)
    assert check["different_outputs"] == [] and check["recovery_directory"] is None
    stages = root / ".venv/generation-staging"
    assert list(stages.glob("catalog-*")) == [Path(result["recovery_directory"])]
    assert before == {relative: publication.signature(root / relative) for relative in catalog.GENERATED_OUTPUTS}
    (root / "docs/methodology.md").write_text("drift", encoding="utf-8")
    assert catalog.main(["--source-root", str(sources), "--check", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["different_outputs"] == ["docs/methodology.md"]
    assert (root / "docs/methodology.md").read_text() == "drift"


def test_generator_reads_dependency_graph_from_the_collection_root(complete_generator, capsys):
    root, sources = complete_generator
    source = sources / "fixture/skills/example"
    qualified = root / "qualified"
    for folder, version in ((source, "1.0.0"), (qualified, "1.1.0")):
        dependencies = {"fixture": f"^{version}"}
        catalog.write_json(folder / "package.json", {"name": "example", "dependencies": dependencies})
        catalog.write_json(
            folder / "package-lock.json",
            {"lockfileVersion": 3, "packages": {"": {"dependencies": dependencies}}},
        )
    originals = {name: (source / name).read_bytes() for name in ("package.json", "package-lock.json")}
    replacements = {name: (qualified / name).read_bytes() for name in originals}
    registry = root / "data/dependency_graphs.json"
    catalog.write_json(
        registry,
        {
            "graphs": [
                {
                    "id": "fixture-graph-1.1",
                    "source_repo": "fixture/example",
                    "source_commit": "a" * 40,
                    "source_path": "skills/example/SKILL.md",
                    "direct_floors": {"fixture": "^1.1.0"},
                    "files": {
                        name: {
                            "source_sha256": hashlib.sha256(original).hexdigest(),
                            "replacement_path": f"qualified/{name}",
                            "replacement_sha256": hashlib.sha256(replacements[name]).hexdigest(),
                        }
                        for name, original in originals.items()
                    },
                }
            ]
        },
    )
    original_registry = registry.read_bytes()
    assert catalog.main(["--source-root", str(sources), "--json"]) == 0
    capsys.readouterr()
    [entry] = json.loads((root / "data/skills_catalog.json").read_bytes())
    assert entry["dependency_graph"] == "fixture-graph-1.1"
    mirror = root / entry["mirrored_path"]
    assert {name: (mirror / name).read_bytes() for name in replacements} == replacements
    assert catalog.main(["--source-root", str(sources), "--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["different_outputs"] == []
    assert {name: (source / name).read_bytes() for name in originals} == originals
    assert registry.read_bytes() == original_registry


@pytest.fixture
def scoped_generator(complete_generator, capsys):
    root, sources = complete_generator
    source = sources / "other/skills/unrelated"
    source.mkdir(parents=True)
    (source / "SKILL.md").write_text(
        "---\nname: unrelated\ndescription: An independent fixture.\n---\n# Workflow\n", encoding="utf-8"
    )
    catalog.SOURCES.append({**catalog.SOURCES[0], "repo": "fixture/other", "dir": "other"})
    assert catalog.main(["--source-root", str(sources), "--json"]) == 0
    capsys.readouterr()
    return root, sources


@pytest.mark.parametrize("legacy", [False, True])
def test_scoped_refresh_uses_only_selected_checkout_and_preserves_other_locks(
    scoped_generator, monkeypatch, capsys, legacy
):
    root, sources = scoped_generator
    before = json.loads((root / "data/skills_catalog.json").read_text())
    lock_path = root / "data/source_lock.json"
    old_lock = json.loads(lock_path.read_text())
    if legacy:
        catalog.write_json(
            lock_path,
            {**old_lock, "lock_version": 1, "source_root": str(sources), "unused_staged_source_dirs": ["extra"]},
        )
    retained = next(entry for entry in before if entry["source_repo"] == "fixture/other")
    mirror_signature = publication.signature(root / retained["mirrored_path"])
    # Its source checkout is deliberately unavailable: the locked mirror is the
    # verified input, so a scoped refresh must not access or re-resolve its Git HEAD.
    (sources / "other").rename(sources / "unavailable-other")
    (sources / "fixture/skills/example/new.txt").write_text("new public resource\n", encoding="utf-8")
    original_git = catalog.run_git

    def git(path, *args):
        assert path == sources / "fixture"
        if args == ("rev-parse", "HEAD"):
            return "c" * 40
        return original_git(path, *args)

    monkeypatch.setattr(catalog, "run_git", git)
    arguments = ["--source-root", str(sources), "--refresh-source", "fixture/example", "--json"]
    assert catalog.main(arguments) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["refreshed_sources"] == ["fixture/example"] and result["retained_skills"] == 1
    after = json.loads((root / "data/skills_catalog.json").read_text())
    assert next(entry for entry in after if entry["source_repo"] == "fixture/other") == retained
    assert publication.signature(root / retained["mirrored_path"]) == mirror_signature
    lock = json.loads((root / "data/source_lock.json").read_text())
    assert lock["sources"][1] == old_lock["sources"][1]
    assert lock["sources"][0]["commit_sha"] == "c" * 40
    assert lock["lock_version"] == 2 and lock.keys() == old_lock.keys()
    updated = next(entry for entry in after if entry["source_repo"] == "fixture/example")
    assert (root / updated["mirrored_path"] / "new.txt").read_text() == "new public resource\n"
    assert catalog.main([*arguments, "--check"]) == 0
    assert json.loads(capsys.readouterr().out)["different_outputs"] == []


def test_scoped_refresh_splits_one_repository_into_two_disjoint_pins(complete_generator, monkeypatch, capsys):
    root, sources = complete_generator
    old_skill = sources / "fixture/skills/next/SKILL.md"
    old_skill.parent.mkdir()
    old_skill.write_text("---\nname: next\ndescription: An earlier workflow.\n---\n# Earlier\n", encoding="utf-8")
    assert catalog.main(["--source-root", str(sources), "--credential-policy", "2"]) == 0
    capsys.readouterr()
    before = json.loads((root / "data/skills_catalog.json").read_text(encoding="utf-8"))
    earlier, next_skill = before
    assert earlier["name"] == "example" and next_skill["name"] == "next"

    original = catalog.SOURCES[0]
    stable = {**original, "dir": "stable", "tag": "v2", "skill_paths": ["skills/next/SKILL.md"]}
    monkeypatch.setattr(catalog, "SOURCES", [{**original, "skill_paths": ["skills/example/SKILL.md"]}, stable])
    updated = sources / "stable/skills/next/SKILL.md"
    updated.parent.mkdir(parents=True)
    updated.write_text(
        "---\nname: next\ndescription: A revised workflow.\n---\n# Revised\n", encoding="utf-8", newline="\n"
    )
    unselected = sources / "stable/skills/unselected/SKILL.md"
    unselected.parent.mkdir()
    unselected.write_text("---\nname: unselected\ndescription: Out of scope.\n---\n# Unselected\n", encoding="utf-8")

    original_git = catalog.run_git

    def git(path, *args):
        if path.name == "stable" and args in {("rev-parse", "HEAD"), ("rev-parse", "v2^{commit}")}:
            return "c" * 40
        return original_git(path, *args)

    monkeypatch.setattr(catalog, "run_git", git)
    arguments = ["--source-root", str(sources), "--refresh-source", "fixture/example", "--json"]
    assert catalog.main(arguments) == 0
    capsys.readouterr()
    after = json.loads((root / "data/skills_catalog.json").read_text(encoding="utf-8"))
    assert after[0] == earlier
    assert after[1]["id"] == next_skill["id"]
    assert after[1]["commit_sha"] == "c" * 40
    assert after[1]["credential_policy_version"] == 2
    assert (root / after[1]["mirrored_path"] / "SKILL.md").read_bytes() == updated.read_bytes()
    records = json.loads((root / "data/source_lock.json").read_text(encoding="utf-8"))["sources"]
    assert [(row["repo"], row["selected_ref"], row["skill_count"]) for row in records] == [
        ("fixture/example", "default-branch HEAD", 1),
        ("fixture/example", "v2", 1),
    ]
    assert catalog.main([*arguments, "--check"]) == 0
    assert json.loads(capsys.readouterr().out)["different_outputs"] == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("skill_file_sha256", "b" * 64),
        ("source_path", "other/SKILL.md"),
        ("install_name", "other-name"),
        ("credential_policy_version", 2),
        ("file_modes", {}),
        ("dependency_graph", "unrecorded-graph"),
    ],
)
def test_scoped_refresh_rejects_lock_catalog_disagreement(scoped_generator, field, value):
    root, sources = scoped_generator
    path = root / "data/source_lock.json"
    lock = json.loads(path.read_text())
    lock["sources"][1]["skills"][0][field] = value
    path.write_text(json.dumps(lock), encoding="utf-8")
    before = {relative: publication.signature(root / relative) for relative in catalog.GENERATED_OUTPUTS}
    with pytest.raises(ValueError, match="source lock differs"):
        catalog.main(["--source-root", str(sources), "--refresh-source", "fixture/example"])
    assert before == {relative: publication.signature(root / relative) for relative in catalog.GENERATED_OUTPUTS}
    assert len(catalog.SOURCES) == 2


def test_scoped_refresh_rejects_modified_retained_mirror(scoped_generator):
    root, sources = scoped_generator
    entries = json.loads((root / "data/skills_catalog.json").read_text())
    retained = next(entry for entry in entries if entry["source_repo"] == "fixture/other")
    path = root / retained["mirrored_path"] / "SKILL.md"
    path.write_text("changed mirror", encoding="utf-8")
    with pytest.raises(ValueError, match="mirror changed"):
        catalog.main(["--source-root", str(sources), "--refresh-source", "fixture/example"])
    assert path.read_text() == "changed mirror"


def test_scoped_refresh_does_not_silently_rename_retained_skills(scoped_generator):
    root, sources = scoped_generator
    old_catalog = json.loads((root / "data/skills_catalog.json").read_text())
    retained = next(entry for entry in old_catalog if entry["source_repo"] == "fixture/other")
    before = publication.signature(root / retained["mirrored_path"])
    path = sources / "fixture/skills/example/SKILL.md"
    path.write_text(path.read_text().replace("name: example", "name: unrelated"), encoding="utf-8")
    assert catalog.main(["--source-root", str(sources), "--refresh-source", "fixture/example"]) == 0
    updated = json.loads((root / "data/skills_catalog.json").read_text())
    assert next(entry for entry in updated if entry["source_repo"] == "fixture/other") == retained
    assert publication.signature(root / retained["mirrored_path"]) == before
    refreshed = next(entry for entry in updated if entry["source_repo"] == "fixture/example")
    assert refreshed["name"] == "unrelated"
    assert refreshed["install_name"] != retained["install_name"]
    assert len(catalog.SOURCES) == 2


def test_scoped_refresh_rejects_unknown_source_without_publication(scoped_generator):
    root, sources = scoped_generator
    before = publication.signature(root / "data")
    with pytest.raises(ValueError, match="already locked"):
        catalog.main(["--source-root", str(sources), "--refresh-source", "unknown/repo"])
    assert publication.signature(root / "data") == before


def test_scoped_refresh_requires_selected_source_to_still_contain_skills(scoped_generator):
    root, sources = scoped_generator
    (sources / "fixture/skills/example/SKILL.md").unlink()
    before = publication.signature(root / "included/skills")
    with pytest.raises(ValueError, match="no longer contains"):
        catalog.main(["--source-root", str(sources), "--refresh-source", "fixture/example"])
    assert publication.signature(root / "included/skills") == before
    assert len(catalog.SOURCES) == 2


def test_scoped_refresh_materializes_legacy_git_modes_without_changing_resources(scoped_generator, monkeypatch, capsys):
    root, sources = scoped_generator
    helper = sources / "other/skills/unrelated/helper.sh"
    helper.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8", newline="\n")
    helper.chmod(0o755)
    # Model the legacy index-only executable bit, including NTFS where chmod
    # cannot express it. The staging tree deliberately has no corresponding index.
    monkeypatch.setattr(
        catalog,
        "_git_modes",
        lambda path: {path / "helper.sh": 0o100755} if path.name == "unrelated" and ".venv" not in path.parts else {},
    )
    assert catalog.main(["--source-root", str(sources), "--json"]) == 0
    capsys.readouterr()
    catalog_path = root / "data/skills_catalog.json"
    entries = json.loads(catalog_path.read_text())
    retained = next(entry for entry in entries if entry["source_repo"] == "fixture/other")
    retained.pop("file_modes")
    catalog_path.write_text(json.dumps(entries), encoding="utf-8")
    lock_path = root / "data/source_lock.json"
    lock = json.loads(lock_path.read_text())
    lock["sources"][1]["skills"][0].pop("file_modes")
    lock_path.write_text(json.dumps(lock), encoding="utf-8")
    signature = publication.signature(root / retained["mirrored_path"])
    args = ["--source-root", str(sources), "--refresh-source", "fixture/example", "--json"]
    assert catalog.main(args) == 0
    capsys.readouterr()
    new = next(entry for entry in json.loads(catalog_path.read_text()) if entry["id"] == retained["id"])
    assert new["file_modes"]["helper.sh"] == "100755"
    assert {key: value for key, value in new.items() if key != "file_modes"} == retained
    assert publication.signature(root / retained["mirrored_path"]) == signature
    assert json.loads(lock_path.read_text())["sources"][1]["skills"][0]["file_modes"] == new["file_modes"]
    assert catalog.main([*args, "--check"]) == 0
    assert json.loads(capsys.readouterr().out)["different_outputs"] == []


def test_generator_v2_records_policy_and_preserves_original_source(complete_generator, monkeypatch, capsys):
    import validate_source_lock

    root, sources = complete_generator
    original = sources / "fixture/skills/example/SKILL.md"
    text = "---\nname: example\ndescription: " + "sk_" + "live_" + "exampleValue123\n---\n# Workflow\n"
    original.write_text(text, encoding="utf-8", newline="\n")
    old_policy = catalog.CREDENTIAL_POLICY_VERSION
    args = ["--source-root", str(sources), "--credential-policy", "2", "--json"]
    assert catalog.main(args) == 0
    capsys.readouterr()
    assert old_policy == catalog.CREDENTIAL_POLICY_VERSION
    entries = json.loads((root / "data/skills_catalog.json").read_text("utf-8"))
    entry = entries[0]
    lock = json.loads((root / "data/source_lock.json").read_text("utf-8"))
    assert entry["credential_policy_version"] == lock["sources"][0]["skills"][0]["credential_policy_version"] == 2
    assert entry["description"] == "<STRIPE_SERVER_KEY>"
    assert "<STRIPE_SERVER_KEY>" in (root / entry["mirrored_path"] / "SKILL.md").read_text("utf-8")
    assert original.read_text("utf-8") == text
    assert catalog.main([*args, "--check"]) == 0
    assert json.loads(capsys.readouterr().out)["different_outputs"] == []
    monkeypatch.setattr(validate_source_lock, "ROOT", root)
    monkeypatch.setattr(validate_source_lock, "run_git", catalog.run_git)
    report = validate_source_lock.Report()
    validate_source_lock.validate_sources_structure(lock, report)
    validate_source_lock.validate_mirrors(lock, report)
    validate_source_lock.validate_live_checkouts(lock, sources, strict=True, report=report)
    assert report.errors == []


def test_generator_late_failure_does_not_publish_metadata(complete_generator, monkeypatch):
    root, sources = complete_generator
    before = publication.signature(root / "data")

    def fail(*args, **kwargs):
        raise OSError("documentation generation failed after catalog writes")

    monkeypatch.setattr(catalog, "write_docs", fail)
    with pytest.raises(OSError, match="documentation generation failed"):
        catalog.main(["--source-root", str(sources)])
    assert publication.signature(root / "data") == before
    assert (root / "README.md").read_text() == "previous README"
    assert not (root / "included").exists()
    assert root == catalog.ROOT and sources == catalog.SOURCE_ROOT


def test_generator_missing_output_does_not_delete_existing_files(complete_generator, monkeypatch):
    root, sources = complete_generator
    monkeypatch.setattr(catalog, "write_agent_ready_skills", lambda entries, **kwargs: None)
    with pytest.raises(ValueError, match="required generated output is missing"):
        catalog.main(["--source-root", str(sources)])
    assert (root / "README.md").read_text() == "previous README"


def test_catalog_refresh_preserves_independent_schemas_and_artifact_inventories(complete_generator):
    root, sources = complete_generator
    repository = Path(__file__).resolve().parents[1]
    schemas = {path.name: path.read_bytes() for path in (repository / "evaluators").glob("*.schema.json")}
    (root / "evaluators").mkdir()
    for name, content in schemas.items():
        (root / "evaluators" / name).write_bytes(content)
    repair_manifest = root / "included/repaired/skills/manifest.json"
    repair_manifest.parent.mkdir(parents=True)
    repair_manifest.write_text(json.dumps({"repairs": [{"id": "a"}, {"id": "b"}]}), encoding="utf-8")
    adapter_registry = root / "data/external_benchmark_methods.json"
    adapter_registry.write_text(json.dumps({"methods": [{"id": "x"}]}), encoding="utf-8")
    before = {path: path.read_bytes() for path in (repair_manifest, adapter_registry, root / "README.md")}
    args = ["--source-root", str(sources)]
    assert catalog.main(args) == 0
    assert catalog.main([*args, "--check"]) == 0
    assert {path.name: path.read_bytes() for path in (root / "evaluators").glob("*.schema.json")} == schemas
    assert all(path.read_bytes() == content for path, content in before.items())
    assert not any(path.startswith("evaluators/") for path in catalog.GENERATED_OUTPUTS)
    for path in [root / "data/skills_catalog.json", root / "docs/catalog/index.md"]:
        assert b"\r\n" not in path.read_bytes()


def test_independent_artifact_inventory_does_not_affect_catalog_publication(complete_generator):
    root, sources = complete_generator
    registry = root / "data/external_benchmark_methods.json"
    registry.write_text("invalid JSON", encoding="utf-8")
    assert catalog.main(["--source-root", str(sources)]) == 0
    assert registry.read_text(encoding="utf-8") == "invalid JSON"
    assert (root / "README.md").read_text() == "previous README"


@pytest.mark.parametrize("record_kind", ["maintained", "repaired"])
def test_catalog_refresh_requires_history_for_retained_overlay_sources(tmp_path, record_kind):
    identity = {"source_commit": "a" * 40}
    payload: dict[str, object]
    if record_kind == "maintained":
        record = tmp_path / "data/improved_skills_manifest.json"
        payload = {"skills": [{"skill_id": "old-skill", **identity}]}
    else:
        record = tmp_path / "included/repaired/skills/example/repair.json"
        payload = {"source_skill_id": "old-skill", "source_mirror": "included/skills/example", **identity}
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="source refresh would orphan recorded evidence"):
        catalog.require_source_history(tmp_path, [{"id": "old-skill", "commit_sha": "b" * 40}])


def test_source_head_change_between_collection_and_lock_rejected(complete_generator):
    _, _ = complete_generator
    entries = catalog.collect()
    entries[0]["commit_sha"] = "c" * 40
    with pytest.raises(ValueError, match="HEAD changed after collection"):
        catalog.build_source_lock(entries)


def test_dirty_source_cannot_be_claimed_as_a_pinned_commit(complete_generator, monkeypatch):
    _, sources = complete_generator
    run_git = catalog.run_git
    monkeypatch.setattr(
        catalog,
        "run_git",
        lambda path, *args: " M skills/example/SKILL.md" if args[0] == "status" else run_git(path, *args),
    )
    with pytest.raises(ValueError, match="uncommitted changes"):
        catalog.main(["--source-root", str(sources)])


def test_source_changed_during_collection_rejected(complete_generator, monkeypatch):
    entries = catalog.collect()
    run_git = catalog.run_git
    monkeypatch.setattr(
        catalog,
        "run_git",
        lambda path, *args: " M skills/example/SKILL.md" if args[0] == "status" else run_git(path, *args),
    )
    with pytest.raises(ValueError, match="changed during collection"):
        catalog.build_source_lock(entries)


def test_source_date_epoch_overrides_previous_generation_date(complete_generator, monkeypatch, capsys):
    root, sources = complete_generator
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1790960401")
    assert catalog.main(["--source-root", str(sources), "--json"]) == 0
    capsys.readouterr()
    assert json.loads((root / "data/source_lock.json").read_text())["generated_on"] == "2026-10-02"
