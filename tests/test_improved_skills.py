from __future__ import annotations

import copy
import hashlib
import json
import shutil
from pathlib import Path

import package_skills
import pytest
import validate_improved_skills as overlays
import verify_skill_intervention as intervention
import yaml
from _lib_b.frontmatter_utils import parse
from _lib_b.io_utils import read_json
from archive_catalog_source import git_bytes
from build_catalog import sha256_file


def test_experimental_overlays_preserve_original_sources(overlay_inputs):
    manifest, catalog = overlay_inputs
    assert not overlays.validate(manifest, catalog, overlays.ROOT)


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_frozen_trials_keep_their_original_instruction_bytes(version):
    protocol = read_json(overlays.ROOT / f"benchmarks/agent-effectiveness/development/protocol-{version}.json")
    skills = protocol["conditions"]["improved"]["skills"]
    assert skills
    for skill in skills:
        assert sha256_file(overlays.ROOT / skill["path"]) == skill["sha256"]


@pytest.fixture(scope="module")
def overlay_inputs():
    root = overlays.ROOT
    return read_json(root / "data/improved_skills_manifest.json"), read_json(root / "data/skills_catalog.json")


@pytest.fixture
def single_overlay(overlay_inputs):
    """Isolate a field mutation without rescanning every unrelated package."""
    manifest, catalog = overlay_inputs
    return {**manifest, "skills": [copy.deepcopy(manifest["skills"][0])]}, catalog


def test_all_overlay_diagnostics_survive_earlier_failures(overlay_inputs):
    manifest, catalog = overlay_inputs
    invalid = [{**item, "source_url": ""} for item in manifest["skills"]]
    report = overlays.validate({**manifest, "skills": invalid}, catalog, overlays.ROOT)
    assert report == [f"{item['skill_id']}: provenance URL differs from the recorded source" for item in invalid]


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("source_commit", "0" * 40, "source commit"),
        ("source_file_sha256", "0" * 64, "original provenance"),
        ("overlay_sha256", "0" * 64, "overlay hash"),
        ("performance_status", "superior", "performance claims"),
        ("overlay_path", "../outside", "escapes"),
        ("license", "unknown", "license notice"),
        ("license_file_sha256", "0" * 64, "license notice hash"),
        ("original_raw_sha256", None, "original provenance bytes"),
        ("original_raw_sha256", "0" * 64, "original provenance bytes"),
        ("package_file_sha256", {}, "complete package file hashes"),
        ("package_file_sha256", {"SKILL.md": "0" * 64}, "package file coverage or hash mismatch"),
        ("package_file_sha256", {"../escaped.py": "0" * 64}, "invalid package hash record"),
    ],
)
def test_fabricated_or_stale_overlay_evidence_is_rejected(single_overlay, field, value, message):
    manifest, catalog = single_overlay
    (item,) = manifest["skills"]
    item[field] = value
    errors = overlays.validate(manifest, catalog, overlays.ROOT)
    assert any(error.startswith(item["skill_id"] + ":") and message in error for error in errors)


def test_absolute_manifest_paths_rejected(tmp_path):
    with pytest.raises(ValueError, match="relative strings"):
        overlays.inside(tmp_path, str(tmp_path / "file"))
    assert overlays.inside(tmp_path, "relative/file") == tmp_path / Path("relative/file")


@pytest.mark.parametrize(
    "path", [".", "relative//file", "relative/../file", r"relative\file", "drive:file", "null\x00file"]
)
def test_noncanonical_relative_manifest_paths_rejected(tmp_path, path):
    with pytest.raises(ValueError, match="canonical relative POSIX paths"):
        overlays.inside(tmp_path, path)


@pytest.mark.parametrize("version", [True, 1.0])
def test_manifest_version_requires_the_declared_integer(single_overlay, version):
    manifest, catalog = single_overlay
    manifest["manifest_version"] = version
    assert overlays.validate(manifest, catalog, overlays.ROOT) == ["unsupported manifest_version"]
    with pytest.raises(ValueError, match="unsupported overlay manifest version"):
        overlays.committed_overlay(manifest, manifest["skills"][0]["skill_id"])


@pytest.mark.parametrize(
    "manifest",
    [None, [], {}, {"manifest_version": 1, "skills": [None]}, {"manifest_version": 1, "skills": [{"skill_id": []}]}],
)
def test_malformed_manifest_rejected_without_crashing(manifest, tmp_path):
    assert overlays.validate(manifest, [], tmp_path)


def test_changed_bundled_script_is_rejected(tmp_path):
    manifest = read_json(overlays.ROOT / "data/improved_skills_manifest.json")
    item = next(
        record for record in manifest["skills"] if record["skill_id"] == "anthropics-skills-skills-mcp-builder-skill-md"
    )
    catalog = read_json(overlays.ROOT / "data/skills_catalog.json")
    source = next(record for record in catalog if record["id"] == item["skill_id"])
    shutil.copytree(overlays.ROOT / item["overlay_path"], tmp_path / item["overlay_path"])
    mirror = tmp_path / source["mirrored_path"]
    mirror.mkdir(parents=True)
    shutil.copyfile(overlays.ROOT / source["mirrored_path"] / "SKILL.md", mirror / "SKILL.md")
    selected = {"manifest_version": 1, "skills": [item]}
    assert overlays.validate(selected, catalog, tmp_path) == []
    script = tmp_path / item["overlay_path"] / "scripts/qualify_sdk.py"
    script.write_text(script.read_text(encoding="utf-8") + "\n# changed helper\n", encoding="utf-8")
    assert any(
        "package file coverage or hash mismatch" in error for error in overlays.validate(selected, catalog, tmp_path)
    )


@pytest.fixture
def refresh_workspace(tmp_path, monkeypatch):
    source_root = overlays.ROOT
    records = read_json(source_root / "data/improved_skills_manifest.json")
    skill_id = "anthropics-skills-skills-mcp-builder-skill-md"
    item = next(row for row in records["skills"] if row["skill_id"] == skill_id)
    entries = read_json(source_root / "data/skills_catalog.json")
    original = next(row for row in entries if row["id"] == skill_id)
    package = tmp_path / item["overlay_path"]
    shutil.copytree(source_root / item["overlay_path"], package)
    mirror = tmp_path / original["mirrored_path"] / "SKILL.md"
    mirror.parent.mkdir(parents=True)
    shutil.copyfile(source_root / original["mirrored_path"] / "SKILL.md", mirror)
    data = tmp_path / "data"
    data.mkdir()
    (data / "skills_catalog.json").write_text(json.dumps([original]), encoding="utf-8")
    manifest = data / "improved_skills_manifest.json"
    manifest.write_text(json.dumps({"manifest_version": 1, "skills": [item]}), encoding="utf-8")
    monkeypatch.setattr(overlays, "ROOT", tmp_path)
    return manifest, package, item, skill_id


@pytest.mark.parametrize(
    "raw",
    [b'{"trace":["unknown"]}', b'{"a":[]}', b"[" * 1500 + b"]" * 1500, b" " * 4097],
)
def test_invalid_action_declarations_block_refresh_and_export(refresh_workspace, capsys, raw):
    manifest, package, item, skill_id = refresh_workspace
    path = package / overlays.ACTION_PATH
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(raw)
    item["package_file_sha256"][overlays.ACTION_PATH] = overlays.sha256_file(path)
    manifest.write_text(json.dumps({"manifest_version": 1, "skills": [item]}), encoding="utf-8")
    before = manifest.read_bytes()
    assert overlays.main(["--refresh-package", skill_id, "--json"]) == 1
    assert "procedure declaration" in str(json.loads(capsys.readouterr().out)["errors"]).lower()
    assert manifest.read_bytes() == before
    row = (f"{item['overlay_path']}/{overlays.ACTION_PATH}", "100644", "a" * 40, raw)
    with pytest.raises(ValueError, match="(?i)procedure declaration"):
        list(overlays.verified_overlay_files(item, [row]))


@pytest.mark.parametrize(
    "body",
    [
        "Use trace-path to inspect the caller.",
        "Use `trace-path-extra` to inspect the caller.",
        "<!-- Use `trace-path` to inspect the caller. -->",
        "~~~md\nUse `trace-path` to inspect the caller.\n~~~",
        "![`trace-path`](logo.png)",
    ],
)
def test_missing_procedure_name_blocks_both_sources(refresh_workspace, capsys, body):
    manifest, package, item, skill_id = refresh_workspace
    guide = package / "SKILL.md"
    meta, _ = parse(guide.read_text(encoding="utf-8"))
    meta["description"] = "Example `trace-path` in metadata alone"
    guide.write_text(f"---\n{yaml.safe_dump(meta)}---\n{body}\n", encoding="utf-8")
    rules = package / overlays.ACTION_PATH
    rules.parent.mkdir(exist_ok=True)
    rules.write_text('{"trace-path":["read-code"]}', encoding="utf-8")
    files = item["package_file_sha256"]
    files[overlays.ACTION_PATH] = overlays.sha256_file(rules)
    files["SKILL.md"] = item["overlay_sha256"] = overlays.sha256_file(guide)
    manifest.write_text(json.dumps({"manifest_version": 1, "skills": [item]}), encoding="utf-8")
    before = manifest.read_bytes()
    assert overlays.main(["--refresh-package", skill_id, "--json"]) == 1
    assert "trace-path" in str(json.loads(capsys.readouterr().out)["errors"])
    assert manifest.read_bytes() == before

    entries = [(f"{item['overlay_path']}/{name}", "100644", "a" * 40, (package / name).read_bytes()) for name in files]
    for ordered in (entries, entries[::-1]):
        with pytest.raises(ValueError, match="trace-path"):
            list(overlays.verified_overlay_files(item, ordered))


def _blob_id(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()


@pytest.mark.parametrize("kind", ["exact", "catalog_transform", "checkout", "wrong_blob", "wrong_source", "oversize"])
def test_compare_original_is_read_only_and_distinguishes_checkout_drift(refresh_workspace, capsys, kind):
    manifest, _, item, skill_id = refresh_workspace
    path = overlays.ROOT / item["original_path"]
    source = overlays.ROOT / "download.md"
    clean = path.read_bytes().replace(b"\r\n", b"\n")
    saved = clean.replace(b"\n", b"\r\n") if kind == "checkout" else clean
    path.write_bytes(saved)
    item["original_raw_sha256"] = hashlib.sha256(saved).hexdigest()
    manifest.write_text(json.dumps({"manifest_version": 1, "skills": [item]}), encoding="utf-8")
    raw = clean
    if kind == "catalog_transform":
        raw = clean.replace(b"\n", b"  \r\n")
    elif kind == "wrong_source":
        raw = b"unrelated example\n"
    elif kind == "oversize":
        raw = b"x" * (1024**2 + 1)
    source.write_bytes(raw)
    blob = "0" * 40 if kind == "wrong_blob" else _blob_id(raw)
    before = manifest.read_bytes()
    code = overlays.main(["--compare-original", skill_id, str(source), blob, "--json"])
    result = json.loads(capsys.readouterr().out)
    if kind in {"exact", "catalog_transform"}:
        assert code == 0 and not result["errors"]
        assert result["comparison"] == kind
        assert result["upstream_blob"] == blob
        assert result["preserved_sha256"] == item["original_raw_sha256"]
        assert result["upstream_sha256"] == hashlib.sha256(raw).hexdigest()
    else:
        assert code == 1 and result["errors"]
        assert "unrelated example" not in str(result)
    assert manifest.read_bytes() == before and path.read_bytes() == saved and source.read_bytes() == raw


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("description", " " + "x" * 1024, "description"),
        ("description", " " * 3, "description"),
        ("compatibility", None, "compatibility"),
        ("compatibility", 123, "compatibility"),
        ("compatibility", " ", "compatibility"),
        ("compatibility", "λ" * 501, "compatibility"),
        ("allowed-tools", ["Read"], "allowed-tools"),
        ("metadata", {"count": 1}, "metadata"),
        ("unsupported", True, "unsupported"),
        ("name", "different-name", "directory"),
        ("compatibility", "λ" * 500, None),
        ("description", "λ" * 1024, None),
        ("allowed-tools", "Read Write", None),
    ],
)
def test_refresh_and_packaging_agree_on_maintained_metadata(refresh_workspace, capsys, field, value, error):
    manifest, package, item, skill_id = refresh_workspace
    entry = package / "SKILL.md"
    meta, body = parse(entry.read_text(encoding="utf-8"))
    meta[field] = value
    content = f"---\n{yaml.safe_dump(meta, allow_unicode=True)}---\n{body}".encode()
    entry.write_bytes(content)
    original = manifest.read_bytes()
    status = overlays.main(["--refresh-package", skill_id, "--json"])
    report = json.loads(capsys.readouterr().out)
    details = {
        "id": skill_id,
        "license": item["license"],
        "entrypoint": f".agents/skills/{package.name}/SKILL.md",
        "maintained_entrypoint": f"{item['overlay_path']}/SKILL.md",
    }
    if error:
        assert status == 1 and any(error in failure for failure in report["errors"])
        assert manifest.read_bytes() == original
        with pytest.raises(ValueError, match=error):
            package_skills._maintained_wrapper(content, details)
    else:
        assert status == 0
        installed, description = package_skills._maintained_wrapper(content, details)
        assert parse(installed.decode())[0][field] == value
        assert description == meta["description"]


def test_refresh_writes_only_the_declared_maintained_hashes(refresh_workspace, capsys):
    manifest, package, old, skill_id = refresh_workspace
    # File declaration order is intentional and may differ from alphabetic order.
    old["package_file_sha256"] = dict(sorted(old["package_file_sha256"].items(), reverse=True))
    manifest.write_bytes((json.dumps({"manifest_version": 1, "skills": [old]}, indent=2) + "\n").encode())
    changed = ("SKILL.md", "scripts/qualify_sdk.py")
    for path in changed:
        file = package / path
        file.write_text(file.read_text(encoding="utf-8") + "\n# Revised fixture\n", encoding="utf-8")
    original = manifest.read_bytes()
    assert overlays.main(["--json"]) == 1
    assert manifest.read_bytes() == original
    capsys.readouterr()

    action = ["--refresh-package", skill_id, "--refresh-package", skill_id, "--json"]
    assert overlays.main(action) == 0
    assert json.loads(capsys.readouterr().out)["errors"] == []
    saved = manifest.read_bytes()
    [item] = json.loads(saved)["skills"]
    expected = copy.deepcopy(old)
    for path in changed:
        expected["package_file_sha256"][path] = sha256_file(package / path)
    expected["overlay_sha256"] = expected["package_file_sha256"]["SKILL.md"]
    assert item == expected
    assert saved == (json.dumps({"manifest_version": 1, "skills": [expected]}, indent=2) + "\n").encode()
    assert overlays.main(action) == 0 and manifest.read_bytes() == saved


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("provenance", "original provenance differs"),
        ("membership", "package file coverage or hash mismatch"),
        ("nonregular", "package input must be a regular file"),
        ("unknown", "unknown overlay skill IDs: unknown-overlay-id"),
    ],
)
def test_refresh_keeps_the_manifest_on_invalid_package_or_selection(refresh_workspace, capsys, change, message):
    manifest, package, old, skill_id = refresh_workspace
    action = ["--refresh-package", skill_id, "--json"]
    skill = package / "SKILL.md"
    skill.write_bytes(skill.read_bytes() + b"\n# Revised fixture\n")
    if change == "provenance":
        path = overlays.ROOT / old["original_path"]
        path.write_bytes(path.read_bytes() + b"\nmodified provenance")
    elif change == "membership":
        (package / "unlisted-file.txt").write_text("extra package file", encoding="utf-8")
    elif change == "nonregular":
        path = package / "scripts/qualify_sdk.py"
        path.unlink()
        path.mkdir()
    else:
        action.extend(["--refresh-package", "unknown-overlay-id"])
    previous = manifest.read_bytes()
    assert overlays.main(action) == 1
    assert any(message in error for error in json.loads(capsys.readouterr().out)["errors"])
    assert manifest.read_bytes() == previous


def test_refresh_serializes_writers(refresh_workspace, capsys):
    manifest, package, _, skill_id = refresh_workspace
    skill = package / "SKILL.md"
    skill.write_bytes(skill.read_bytes() + b"\n# Revised fixture\n")
    previous = manifest.read_bytes()
    staging = manifest.parent / ".venv" / (manifest.name + ".refresh")
    staging.mkdir(parents=True)
    action = ["--refresh-package", skill_id, "--json"]
    with overlays._writer_guard(staging):
        assert overlays.main(action) == 1
    assert "publication guard unavailable" in capsys.readouterr().out
    assert manifest.read_bytes() == previous
    assert overlays.main(action) == 0
    assert manifest.read_bytes() != previous


def test_refresh_rejects_a_linked_overlay_root(refresh_workspace, capsys):
    manifest, package, old, skill_id = refresh_workspace
    target = overlays.ROOT / "relocated" / package.name
    target.parent.mkdir()
    package.rename(target)
    try:
        package.symlink_to(target, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"directory symlinks unavailable: {error}")
    previous = manifest.read_bytes()
    assert overlays.main(["--json"]) == 0
    assert json.loads(capsys.readouterr().out)["errors"] == []

    skill = target / "SKILL.md"
    skill.write_bytes(skill.read_bytes() + b"\n# Revised fixture\n")
    assert overlays.main(["--refresh-package", skill_id, "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["errors"] == [f"linked publication path: {old['overlay_path']}"]
    assert manifest.read_bytes() == previous


@pytest.fixture
def package_checkout(refresh_workspace, isolated_package_git):
    manifest, package, item, skill_id = refresh_workspace
    root = overlays.ROOT
    git_bytes(root, "init", "-q", "--initial-branch=main", "--template=")
    git_bytes(root, "config", "--local", "core.autocrlf", "false")

    def commit() -> str:
        script = (package / "scripts/qualify_sdk.py").relative_to(root).as_posix()
        git_bytes(root, "add", "--all")
        git_bytes(root, "update-index", "--chmod=+x", "--", script)
        git_bytes(
            root,
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "--no-gpg-sign",
            "-qm",
            "overlay inventory fixture",
        )
        return git_bytes(root, "rev-parse", "HEAD").decode().strip()

    return manifest, package, item, skill_id, commit


def test_package_inventory_reports_committed_bytes_and_modes(package_checkout, capsys):
    manifest, package, item, skill_id, commit = package_checkout
    name = "scripts/qualify_sdk.py"
    script = package / name
    original = script.read_bytes() + b"\n# Whitespace from the committed fixture  \n"
    script.write_bytes(original)
    normalized = sha256_file(script)
    raw = hashlib.sha256(original).hexdigest()
    assert raw != normalized
    item["package_file_sha256"][name] = normalized
    manifest.write_text(json.dumps({"manifest_version": 1, "skills": [item]}), encoding="utf-8")
    revision = commit()
    script.write_bytes(b"# Local draft\n")
    manifest.write_bytes(b"Local manifest draft\n")
    before = script.read_bytes(), manifest.read_bytes()

    assert overlays.main(["--package-inventory", skill_id, "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["errors"] == []
    assert report["collection_commit"] == revision and report["git_state"] == "committed"
    assert report["source_commit"] == item["source_commit"] and report["original_path"] == item["original_path"]
    assert report["files"].keys() == item["package_file_sha256"].keys()
    assert report["files"][name] == {
        "recorded_normalized_sha256": normalized,
        "raw_sha256": raw,
        "git_mode": "100755",
        "git_blob": git_bytes(overlays.ROOT, "rev-parse", f"{revision}:{item['overlay_path']}/{name}").decode().strip(),
    }
    assert (script.read_bytes(), manifest.read_bytes()) == before
    assert not (manifest.parent / ".venv").exists()


@pytest.mark.parametrize("extra_file", [False, True])
def test_package_inventory_requires_exact_id_and_membership(package_checkout, capsys, extra_file):
    _, package, _, skill_id, commit = package_checkout
    if extra_file:
        (package / "unlisted.txt").write_bytes(b"unlisted package member\n")
    commit()
    selection = skill_id if extra_file else package.name
    assert overlays.main(["--package-inventory", selection, "--json"]) == 1
    [error] = json.loads(capsys.readouterr().out)["errors"]
    expected = (
        "committed package inventory differs from the manifest" if extra_file else "must have one skill_id record"
    )
    assert expected in error


def test_refresh_cannot_adopt_normalized_original_drift(refresh_workspace, capsys):
    manifest, _, item, skill_id = refresh_workspace
    original = overlays.ROOT / item["original_path"]
    before = manifest.read_bytes()
    original.write_bytes(original.read_bytes() + b"  \n")
    assert sha256_file(original) == item["source_file_sha256"]
    assert overlays.main(["--refresh-package", skill_id, "--json"]) == 1
    assert any("original provenance bytes" in error for error in json.loads(capsys.readouterr().out)["errors"])
    assert manifest.read_bytes() == before


def test_inventory_rejects_normalized_original_drift(package_checkout, capsys):
    _, _, item, skill_id, commit = package_checkout
    original = overlays.ROOT / item["original_path"]
    original.write_bytes(original.read_bytes() + b"\n")
    assert sha256_file(original) == item["source_file_sha256"]
    commit()
    assert overlays.main(["--package-inventory", skill_id, "--json"]) == 1
    assert "original provenance bytes" in json.loads(capsys.readouterr().out)["errors"][0]


def test_package_inventory_requires_committed_normalized_hashes(package_checkout, capsys):
    _, package, _, skill_id, commit = package_checkout
    script = package / "scripts/qualify_sdk.py"
    script.write_bytes(script.read_bytes() + b"\n# Add a new committed operation\n")
    commit()

    assert overlays.main(["--package-inventory", skill_id, "--json"]) == 1
    [error] = json.loads(capsys.readouterr().out)["errors"]
    assert "committed package bytes differ from the normalized digest for scripts/qualify_sdk.py" in error


def test_overlay_accepts_validated_historical_source_and_checks_current_mirror(tmp_path, monkeypatch, capsys):
    manifest = read_json(overlays.ROOT / "data/improved_skills_manifest.json")
    item = manifest["skills"][0]
    source = next(row for row in read_json(overlays.ROOT / "data/skills_catalog.json") if row["id"] == item["skill_id"])
    if source["commit_sha"] != item["source_commit"]:
        from _source_history import resolve_entry

        source, _ = resolve_entry(overlays.ROOT, source, item["skill_id"], item["source_commit"])
    shutil.copytree(overlays.ROOT / item["overlay_path"], tmp_path / item["overlay_path"])
    relative = "artifacts/source-history/example/SKILL.md"
    snapshot = tmp_path / relative
    snapshot.parent.mkdir(parents=True)
    raw = (tmp_path / item["original_path"]).read_bytes()
    snapshot.write_bytes(raw)
    versions = [
        {
            "entry": source,
            "observed_catalog_revision": "a" * 40,
            "observed_catalog_sha256": "b" * 64,
            "skill_snapshot": relative,
            "skill_snapshot_sha256": hashlib.sha256(raw).hexdigest(),
        }
    ]
    mirror = tmp_path / source["mirrored_path"] / "SKILL.md"
    mirror.parent.mkdir(parents=True)
    mirror.write_text("# Updated source\n", encoding="utf-8")
    current = {**source, "commit_sha": "d" * 40, "skill_file_sha256": sha256_file(mirror)}
    selected = {"manifest_version": 1, "skills": [item]}
    assert any("source commit is absent" in error for error in overlays.validate(selected, [current], tmp_path))

    history = tmp_path / "data/catalog_source_history.json"
    history.parent.mkdir()
    history.write_text(json.dumps({"schema_version": 1, "versions": versions}), encoding="utf-8")
    assert overlays.validate(selected, [current], tmp_path) == []
    monkeypatch.setattr(overlays, "ROOT", tmp_path)
    (history.parent / "skills_catalog.json").write_text(json.dumps([current]), encoding="utf-8")
    (history.parent / "improved_skills_manifest.json").write_text(json.dumps(selected), encoding="utf-8")
    assert overlays.main(["--compare-original", item["skill_id"], str(snapshot), _blob_id(raw)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["historical"] is True and result["comparison"] == "exact"
    assert result["source_commit"] == source["commit_sha"]
    mirror.write_text("# Unexpected mirror edit\n", encoding="utf-8")
    assert any(
        "immutable source mirror was changed" in error for error in overlays.validate(selected, [current], tmp_path)
    )
    snapshot.write_bytes(raw + b"tampered")
    assert any("snapshot bytes changed" in error for error in overlays.validate(selected, [current], tmp_path))


def _chat_request(system: str, user: str = "private task", seed: int | bool = 1) -> bytes:
    return json.dumps(
        {
            "model": "fixture",
            "options": {"seed": seed},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()


def test_intervention_matches_historical_package_only(package_checkout, monkeypatch, capsys):
    manifest, package, _, skill_id, commit = package_checkout
    monkeypatch.setattr(intervention, "ROOT", overlays.ROOT)
    original = (package / "SKILL.md").read_bytes()
    revision = commit()
    payload = original.decode()
    base = _chat_request("Tool rules β")
    guided = _chat_request("Tool rules β\n\n" + payload)
    # Subsequent commits and local edits must not change the replay identity.
    manifest.write_bytes(b"{}")
    later = commit()
    baseline = package.parent / "private-baseline.json"
    baseline.write_bytes(base)
    added = package.parent / "private-intervention.json"
    added.write_bytes(guided)
    args = ["--check", "--skill", skill_id, "--baseline", str(baseline), "--guided", str(added), "--json", "--commit"]
    assert intervention.main([*args, revision]) == 0
    text = capsys.readouterr().out
    result = json.loads(text)
    assert result["ok"] and result["collection_commit"] == revision and result["skill_id"] == skill_id
    assert result["entrypoint"] == (package / "SKILL.md").relative_to(overlays.ROOT).as_posix()
    assert result["git_blob"] == _blob_id(original)
    for name, value in (("instruction", original), ("baseline", base), ("guided", guided)):
        assert result[name + "_sha256"] == hashlib.sha256(value).hexdigest()
    assert "private" not in text and "Tool rules" not in text
    assert intervention.main([*args, later]) == 1
    assert not json.loads(capsys.readouterr().out)["ok"]
    for change in (payload.rstrip(), payload.replace("\n", "\r\n"), "earlier revision", payload + " more"):
        assert change != payload
        with pytest.raises(ValueError, match="committed skill"):
            intervention.verify_pair(
                overlays.ROOT, revision, skill_id, base, _chat_request("Tool rules β\n\n" + change)
            )
    with pytest.raises(ValueError, match="full collection commit"):
        intervention.verify_pair(overlays.ROOT, "HEAD", skill_id, base, guided)


@pytest.mark.parametrize(
    "guided",
    [
        _chat_request("other\n\nexample"),
        _chat_request("rules\n\nexample", "different task"),
        _chat_request("rules\n\nexample", seed=True),
        _chat_request("rules\n\nexample").replace(b'"fixture"', b'"other"'),
        _chat_request("rules\n\nprivate task"),
        _chat_request("rules\n\n"),
        _chat_request("rules\n\nexample").replace(b'"user"', b'"system"'),
        _chat_request("rules\n\nexample").replace(b'"seed":1', b'"seed":1,"seed":1'),
        _chat_request("rules\n\nexample").replace(b'"seed":1', b'"seed":1.00000000000000001'),
        _chat_request("rules\n\nexample").replace(b'"seed":1', b'"seed":NaN'),
        _chat_request("rules\n\nexample").replace(b'"content":', b'"images":[],"content":'),
        b'{"model":"fixture","messages":[]}',
        b'{"model":false}',
        b"\xff",
        b"x" * (intervention.MAX_REQUEST_BYTES + 1),
    ],
    ids=[
        "prefix",
        "task",
        "typed-seed",
        "model",
        "already-present",
        "blank",
        "role",
        "duplicate",
        "precision",
        "nonfinite",
        "hidden-media",
        "empty",
        "bad-model",
        "encoding",
        "oversize",
    ],
)
def test_intervention_rejects_drift_before_package_access(tmp_path, monkeypatch, guided):
    def unexpected(*args, **kwargs):
        pytest.fail("A mismatched request reached the package lookup")

    monkeypatch.setattr(intervention, "package_inventory", unexpected)
    with pytest.raises(ValueError):
        intervention.verify_pair(tmp_path, "e" * 40, "fixture", _chat_request("rules"), guided)


def test_intervention_cli_omits_private_inputs(tmp_path, capsys):
    private = tmp_path / "private-file"
    args = [
        "--check",
        "--skill",
        "private-id",
        "--commit",
        "a" * 40,
        "--baseline",
        str(private),
        "--guided",
        str(private),
    ]
    for content in (None, b"private-input", _chat_request("same")):
        if content is not None:
            private.write_bytes(content)
        assert intervention.main([*args, "--json"]) == 1
        output = capsys.readouterr()
        assert "private" not in output.out and not output.err
        assert json.loads(output.out)["ok"] is False


def test_intervention_diagnostics_distinguish_mismatches_without_echoing_arguments(tmp_path, capsys):
    baseline, guided = tmp_path / "private-baseline", tmp_path / "private-guided"
    baseline.write_bytes(_chat_request("private instructions"))
    guided.write_bytes(_chat_request("private instructions\n\nexample", "different private task"))
    args = [
        "--check",
        "--skill",
        "private-id",
        "--commit",
        "a" * 40,
        "--baseline",
        str(baseline),
        "--guided",
        str(guided),
    ]
    assert intervention.main(args) == 1
    assert capsys.readouterr().out.strip() == "Other request fields changed"
    with pytest.raises(SystemExit):
        intervention.main([*args, "--unexpected-private-option"])
    assert "private" not in capsys.readouterr().err
