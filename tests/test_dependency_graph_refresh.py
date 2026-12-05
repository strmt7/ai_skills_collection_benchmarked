"""Complete graph publication preserves original skills and rejects tampering."""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
from pathlib import Path

import _catalog_publication as publication
import build_catalog as catalog
import pytest
import refresh_dependency_graph as refresh
from _lib_b import dependency_graphs
from refresh_credential_policy import METADATA


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()


@pytest.fixture
def fixture(tmp_path):
    root, sources = tmp_path / "workspace", tmp_path / "sources"
    checkout = sources / "public-source"
    source = checkout / "skill"
    source.mkdir(parents=True)
    git(checkout, "init", "-q")
    git(checkout, "remote", "add", "origin", "https://github.com/example/public-source")
    (source / "SKILL.md").write_text("---\nname: fixture\ndescription: Independent fixture.\n---\n")
    package = {"name": "fixture", "dependencies": {"fixture": "^1.0.0"}}
    lock = {
        "lockfileVersion": 3,
        "packages": {"": {"dependencies": package["dependencies"]}, "node_modules/fixture": {"version": "1.0.0"}},
    }
    catalog.write_json(source / "package.json", package)
    catalog.write_json(source / "package-lock.json", lock)
    git(checkout, "add", ".")
    git(checkout, "-c", "user.name=AI agent", "-c", "user.email=", "commit", "-qm", "Owned source fixture")
    modes = catalog.skill_file_modes(source)
    tree = catalog.sha256_tree(source, file_modes=modes)
    entry = {
        "id": "fixture",
        "source_repo": "example/public-source",
        "commit_sha": git(checkout, "rev-parse", "HEAD"),
        "source_path": "skill/SKILL.md",
        "mirrored_path": "included/skills/fixture",
        "skill_file_sha256": catalog.sha256_file(source / "SKILL.md"),
        "skill_dir_sha256": tree,
        "file_modes": modes,
    }
    catalog.copy_sanitized_tree(source, root / entry["mirrored_path"], file_modes=modes)
    source_record = {
        "repo": entry["source_repo"],
        "local_dir": "public-source",
        "commit_sha": entry["commit_sha"],
        "tree_sha": git(checkout, "rev-parse", "HEAD^{tree}"),
        "skills": [dict(entry)],
    }
    for relative, value in zip(METADATA, [[entry], {"sources": [source_record]}, [entry], [entry]], strict=True):
        catalog.write_json(root / relative, value)
    new_package = {**package, "dependencies": {"fixture": "^1.1.0"}}
    new_lock = {
        "lockfileVersion": 3,
        "packages": {
            "": {"dependencies": new_package["dependencies"]},
            "node_modules/fixture": {"version": "1.1.0", "license": "MIT"},
        },
    }
    files = {}
    for name, value in (("package.json", new_package), ("package-lock.json", new_lock)):
        destination = root / "graphs" / name
        catalog.write_json(destination, value)
        files[name] = {
            "source_sha256": hashlib.sha256((source / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "replacement_path": destination.relative_to(root).as_posix(),
            "replacement_sha256": hashlib.sha256(destination.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        }
    graph = {
        "id": "fixture-floor",
        "source_repo": entry["source_repo"],
        "source_commit": entry["commit_sha"],
        "source_path": entry["source_path"],
        "source_tree_sha256": tree,
        "previous_mirror_sha256": tree,
        "direct_floors": {"fixture": "^1.1.0"},
        "files": files,
    }
    catalog.write_json(root / "data/dependency_graphs.json", {"graphs": [graph]})
    return root, sources, checkout, source, entry, graph


def test_stage_publish_replay_and_plain_hashing(fixture):
    root, sources, checkout, source, entry, graph = fixture
    original = publication.signature(checkout)
    old_skill = (root / entry["mirrored_path"] / "SKILL.md").read_bytes()
    before = publication.signature(root / entry["mirrored_path"])
    stage, journal, count = refresh.prepare(root, sources, "fixture", "artifacts/refresh.json")
    assert count == 1
    assert publication.signature(root / entry["mirrored_path"]) == before
    publication.publish(root, stage, journal)
    assert publication.signature(checkout) == original
    assert (root / entry["mirrored_path"] / "SKILL.md").read_bytes() == old_skill
    assert catalog.sha256_tree(source, file_modes=entry["file_modes"]) == graph["source_tree_sha256"]
    for relative in METADATA:
        values = json.loads((root / relative).read_bytes())
        records = values["sources"][0]["skills"] if relative == METADATA[1] else values
        assert records[0]["dependency_graph"] == graph["id"]
        assert records[0]["skill_dir_sha256"] == catalog.sha256_tree(
            root / entry["mirrored_path"], file_modes=entry["file_modes"]
        )
        replacements = dependency_graphs.for_entry({**entry, **records[0]}, source, root=root)
        assert records[0]["skill_dir_sha256"] == catalog.sha256_tree(
            source, file_modes=entry["file_modes"], replacements=replacements
        )
    assert refresh.prepare(root, sources, "fixture", "artifacts/refresh.json")[2] == 0


def test_replacements_parse_the_source_declaration_they_verified(fixture, monkeypatch):
    root, _, _, source, _, graph = fixture
    original = source / "package.json"
    read_bytes, read_text = Path.read_bytes, Path.read_text
    verified_reads = 0

    def count_bytes(path):
        nonlocal verified_reads
        if path == original:
            verified_reads += 1
        return read_bytes(path)

    def prevent_reopened_text(path, *args, **kwargs):
        assert path != original, "source declaration must be parsed from the verified bytes"
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_bytes", count_bytes)
    monkeypatch.setattr(Path, "read_text", prevent_reopened_text)
    result = dependency_graphs.replacements(source, graph, root=root)

    assert verified_reads == 1
    assert {name: hashlib.sha256(data).hexdigest() for name, data in result.items()} == {
        name: row["replacement_sha256"] for name, row in graph["files"].items()
    }


@pytest.mark.parametrize("tamper", ["mirror", "source", "graph", "declaration", "pair", "identity", "receipt", "lock"])
def test_invalid_input_never_publishes(fixture, tamper):
    root, sources, checkout, source, entry, graph = fixture
    if tamper == "mirror":
        (root / entry["mirrored_path"] / "SKILL.md").write_text("changed")
    elif tamper == "source":
        (source / "SKILL.md").write_text("changed")
    elif tamper == "identity":
        git(checkout, "remote", "set-url", "origin", "https://github.com/example/different")
    elif tamper == "receipt":
        catalog.write_json(root / "artifacts/refresh.json", {"preserve": True})
    elif tamper == "lock":
        data = json.loads((root / METADATA[1]).read_bytes())
        data["sources"][0]["skills"][0]["skill_dir_sha256"] = "0" * 64
        catalog.write_json(root / METADATA[1], data)
    else:
        name = "package-lock.json" if tamper == "pair" else "package.json"
        destination = root / "graphs" / name
        value = json.loads(destination.read_bytes())
        if tamper == "pair":
            value["packages"][""]["dependencies"] = {"fixture": "^2.0.0"}
        else:
            value["name"] = "unrelated rename"
        catalog.write_json(destination, value)
        if tamper != "graph":
            graph["files"][name]["replacement_sha256"] = hashlib.sha256(
                destination.read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            catalog.write_json(root / "data/dependency_graphs.json", {"graphs": [graph]})
    before = publication.signature(root)
    with pytest.raises(ValueError):
        refresh.prepare(root, sources, "fixture", "artifacts/refresh.json")
    assert publication.signature(root) == before


def test_unlisted_resources_fail_before_copy(fixture, tmp_path):
    _, _, _, source, _, _ = fixture
    with pytest.raises(ValueError, match="absent"):
        catalog.copy_sanitized_tree(source, tmp_path / "output", replacements={"absent": b"content"})
    assert not (tmp_path / "output").exists()


def test_unknown_graph_metadata_fails(fixture):
    root, _, _, source, entry, _ = fixture
    with pytest.raises(ValueError, match="metadata"):
        dependency_graphs.for_entry({**entry, "dependency_graph": "unknown"}, source, root=root)


@pytest.mark.parametrize("previous_id", ["fixture-floor", None, "unknown"])
def test_successive_advisory_graph_requires_exact_predecessor(fixture, previous_id):
    root, sources, _, _, _, graph = fixture
    stage, journal, _ = refresh.prepare(root, sources, "fixture", "artifacts/first-refresh.json")
    publication.publish(root, stage, journal)
    entry = json.loads((root / METADATA[0]).read_bytes())[0]
    original_skill = (root / entry["mirrored_path"] / "SKILL.md").read_bytes()
    updated = copy.deepcopy(graph)
    updated.update(
        id="fixture-floor-second",
        previous_dependency_graph=previous_id,
        previous_mirror_sha256=entry["skill_dir_sha256"],
        direct_floors={"fixture": "^1.2.0"},
    )
    for name in ("package.json", "package-lock.json"):
        previous = root / graph["files"][name]["replacement_path"]
        value = json.loads(previous.read_bytes())
        if name == "package.json":
            value["dependencies"]["fixture"] = "^1.2.0"
        else:
            value["packages"][""]["dependencies"]["fixture"] = "^1.2.0"
            value["packages"]["node_modules/fixture"]["version"] = "1.2.0"
        destination = root / "second-graph" / name
        catalog.write_json(destination, value)
        updated["files"][name].update(
            replacement_path=destination.relative_to(root).as_posix(),
            replacement_sha256=hashlib.sha256(destination.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        )
    catalog.write_json(root / "data/dependency_graphs.json", {"graphs": [updated]})
    before = publication.signature(root / entry["mirrored_path"])
    if previous_id != graph["id"]:
        with pytest.raises(ValueError, match="previous mirror"):
            refresh.prepare(root, sources, "fixture", "artifacts/second-refresh.json")
        assert publication.signature(root / entry["mirrored_path"]) == before
        return
    stage, journal, count = refresh.prepare(root, sources, "fixture", "artifacts/second-refresh.json")
    assert count == 1
    publication.publish(root, stage, journal)
    assert (root / entry["mirrored_path"] / "SKILL.md").read_bytes() == original_skill
    assert json.loads((root / METADATA[0]).read_bytes())[0]["dependency_graph"] == updated["id"]
    assert refresh.prepare(root, sources, "fixture", "artifacts/second-refresh.json")[2] == 0


@pytest.mark.parametrize("change", ["missing", "duplicate"])
def test_catalog_identity_must_be_unique_before_publication(fixture, change):
    """Reject missing or ambiguous skill records without staging any output."""
    root, sources, _, _, _, _ = fixture
    path = root / METADATA[0]
    entries = json.loads(path.read_text(encoding="utf-8"))
    catalog.write_json(path, [] if change == "missing" else entries + entries)
    before = publication.signature(root)
    with pytest.raises(ValueError, match="one catalog record"):
        refresh.prepare(root, sources, "fixture", "artifacts/refresh.json")
    assert publication.signature(root) == before


def test_metadata_change_during_staging_fails_without_publishing(fixture, monkeypatch):
    """A concurrent catalog edit is preserved, and the staged graph is not published."""
    root, sources, _, _, entry, _ = fixture
    before = publication.signature(root / entry["mirrored_path"])
    original_copy = catalog.copy_sanitized_tree

    def copy_then_change(*args, **kwargs):
        """Change a catalog input only after the staged copy has been written."""
        original_copy(*args, **kwargs)
        path = root / METADATA[0]
        entries = json.loads(path.read_text(encoding="utf-8"))
        entries[0]["review_marker"] = "concurrent edit"
        catalog.write_json(path, entries)

    monkeypatch.setattr(catalog, "copy_sanitized_tree", copy_then_change)
    with pytest.raises(ValueError, match="catalog input changed while staging"):
        refresh.prepare(root, sources, "fixture", "artifacts/refresh.json")
    assert publication.signature(root / entry["mirrored_path"]) == before
    assert not (root / "artifacts/refresh.json").exists()
    assert json.loads((root / METADATA[0]).read_text(encoding="utf-8"))[0]["review_marker"] == "concurrent edit"


def test_dependency_graph_change_during_staging_fails_without_publishing(fixture, monkeypatch):
    """Recomputed dependency bytes must match the graph admitted before staging."""
    root, sources, _, _, entry, _ = fixture
    before = publication.signature(root / entry["mirrored_path"])
    original_replacements = dependency_graphs.replacements
    calls = 0

    def changing_replacements(*args, **kwargs):
        """Simulate a graph whose second observation differs from its first."""
        nonlocal calls
        result = original_replacements(*args, **kwargs)
        calls += 1
        if calls == 2:
            result = {**result, "package.json": b"changed during staging"}
        return result

    monkeypatch.setattr(dependency_graphs, "replacements", changing_replacements)
    with pytest.raises(ValueError, match="dependency graph changed while staging"):
        refresh.prepare(root, sources, "fixture", "artifacts/refresh.json")
    assert calls == 2
    assert publication.signature(root / entry["mirrored_path"]) == before
    assert not (root / "artifacts/refresh.json").exists()


@pytest.mark.parametrize("remove_registration", [False, True])
def test_graph_registration_change_during_staging_preserves_current_catalog(fixture, monkeypatch, remove_registration):
    """A graph registration change invalidates the staged dependency update."""
    root, sources, _, _, entry, graph = fixture
    before = {path: publication.signature(root / path) for path in (*METADATA, entry["mirrored_path"])}
    registry = root / "data/dependency_graphs.json"
    updated = {"graphs": [] if remove_registration else [{**graph, "id": "replacement-registration"}]}
    original_copy = catalog.copy_sanitized_tree

    def copy_then_change(*args, **kwargs):
        original_copy(*args, **kwargs)
        catalog.write_json(registry, updated)

    monkeypatch.setattr(catalog, "copy_sanitized_tree", copy_then_change)
    with pytest.raises(ValueError, match="dependency graph registration changed while staging"):
        refresh.prepare(root, sources, "fixture", "artifacts/refresh.json")
    assert {path: publication.signature(root / path) for path in before} == before
    assert json.loads(registry.read_bytes()) == updated
    assert not (root / "artifacts/refresh.json").exists()

    monkeypatch.undo()
    selected = graph if remove_registration else updated["graphs"][0]
    catalog.write_json(registry, {"graphs": [selected]})
    stage, journal, count = refresh.prepare(root, sources, "fixture", "artifacts/refresh.json")
    assert count == 1
    publication.publish(root, stage, journal)
    records = json.loads((root / METADATA[0]).read_bytes())
    assert records[0]["dependency_graph"] == selected["id"]
    assert json.loads((root / "artifacts/refresh.json").read_bytes())["graph"] == selected
