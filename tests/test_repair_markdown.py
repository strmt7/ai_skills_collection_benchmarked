"""Verify the Markdown consumed by agents, independently of repair action counts."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import create_repaired_skill_overlays as repairs
import pytest
from _repair_markdown import literal_examples, repair_markdown_links
from _skill_links import review_links


@pytest.mark.parametrize(
    "literal",
    [
        "`[same](gone.md)`",
        "    [same](gone.md)",
        "~~~md\n[same](gone.md)\n~~~",
        "> ```\n> ![same](gone.md)\n> ```",
        "<!-- [same](gone.md) -->",
        r"\[same](gone.md)",
        "``[`inline`](gone.md)``",
    ],
)
def test_only_the_prose_occurrence_changes(tmp_path, literal):
    text = f"{literal}\n\n[same](gone.md)\n\n{literal}\n"
    revised, changes = repair_markdown_links(text, tmp_path)
    assert revised == text.replace("\n\n[same](gone.md)\n\n", "\n\nsame (unavailable local link target: gone.md)\n\n")
    assert changes == [{"type": "replaced-missing-markdown-link", "label": "same", "target": "gone.md"}]
    assert repair_markdown_links(revised, tmp_path) == (revised, [])


def test_code_remains_parseable_and_does_not_count_as_a_prose_link(tmp_path):
    source = "answer = registry[Handler](config=options, retries=2)"
    text = f"```python\n{source}\n```\n\n![chart](missing.png)"
    revised, actions = repair_markdown_links(text, tmp_path)
    [(kind, language, code)] = literal_examples(revised)
    assert (kind, language) == ("fence", "python")
    assert ast.dump(ast.parse(code)) == ast.dump(ast.parse(source))
    assert revised.endswith("chart (unavailable local image target: missing.png)")
    assert [a["type"] for a in actions] == ["replaced-missing-image-link"]
    assert review_links(tmp_path, revised).examples == ["config=options, retries=2"]


def test_repair_keeps_existing_local_and_remote_destinations(tmp_path):
    (tmp_path / "one two.md").touch()
    keep = "[file](one%20two.md?doc#view) ![image](https://example.org/i) [top](#heading)"
    revised, changes = repair_markdown_links(keep + " [lost](lost%20file.md#here)", tmp_path)
    assert revised.startswith(keep)
    assert [a["target"] for a in changes] == ["lost%20file.md#here"]
    assert not review_links(tmp_path, revised).linked


def test_candidates_cannot_claim_a_preexisting_path(tmp_path):
    (tmp_path / "repair-at-0").mkdir()
    (tmp_path / "repair-at-0/gone").touch()
    text = "[absent](gone) [exists](repair-at-0/gone) `[also](gone)`"
    revised, changes = repair_markdown_links(text, tmp_path)
    assert len(changes) == 1
    assert revised.endswith("[exists](repair-at-0/gone) `[also](gone)`")


def test_resource_copy_uses_navigable_paths_only(tmp_path):
    root, dest = tmp_path / "source", tmp_path / "out"
    root.mkdir()
    dest.mkdir()
    for name in ("real name.md", "template.md"):
        (root / name).write_bytes(b"fixture")
    text = "`[x](template.md)` [read](real%20name.md#title) [current](./)"
    repairs.copy_linked_local_targets(text, root, dest)
    assert list(dest.iterdir()) == [dest / "real name.md"]
    assert (dest / "real name.md").read_bytes() == b"fixture"


def test_repeated_code_occurrences_and_rehashed_corruption_are_detected(tmp_path: Path):
    original = "---\nname: example\ndescription: Used in tests\n---\n\n`[a](b)`\n\n`[a](b)`\n"
    (tmp_path / "provenance").mkdir()
    (tmp_path / "provenance/original.SKILL.md").write_bytes(original.encode())
    damaged = original.removesuffix("\n`[a](b)`\n")
    entry = {"id": "sample"}
    archived = {
        "actions": [],
        "original_skill_text_sha256": repairs.sha256_text(original),
        "repaired_skill_file_sha256": repairs.sha256_text(damaged),
    }
    meta = tmp_path / "repair.json"
    skill = tmp_path / "SKILL.md"
    repairs.write_json(meta, archived)
    skill.write_bytes(damaged.encode())
    with pytest.raises(ValueError, match="changed literal"):
        repairs.verify_overlay(tmp_path, entry, archived)
    revised, record = repairs.restored_overlay(tmp_path, entry, archived)
    assert revised == original and record["example_targets"] == ["b"]
    repairs.write_json(meta, record)
    skill.write_bytes(revised.encode())
    repairs.verify_overlay(tmp_path, entry, archived)
    mutations: list[dict[str, object]] = [{"readiness": "passed"}, {"example_targets": []}, {"actions": []}]
    for mutation in mutations:
        repairs.write_json(meta, {**record, **mutation})
        with pytest.raises(ValueError, match="source replay"):
            repairs.verify_overlay(tmp_path, entry, archived)
    skill.write_bytes(damaged.encode())
    record["repaired_skill_file_sha256"] = repairs.sha256_text(damaged)
    meta.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="source replay"):
        repairs.verify_overlay(tmp_path, entry, archived)


@pytest.mark.parametrize(
    "text",
    [
        "[![thumbnail](missing.png)](absent.md)",
        "[outer [inner](missing)](missing)",
        "[first [second [third](a)](b)](c)",
        "[valid form](missing) [requires human review][ref]\n\n[ref]: other",
    ],
)
def test_ambiguous_destinations_stay_visible_for_review(tmp_path, text):
    before = review_links(tmp_path, text)
    assert before.linked
    revised, changes = repair_markdown_links(text, tmp_path)
    assert (revised, changes) == (text, [])
    assert review_links(tmp_path, revised) == before


def test_repair_cli_collects_individual_errors_and_never_regenerates(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(repairs, "ROOT", tmp_path)
    monkeypatch.setattr(repairs, "REPAIRED_ROOT", tmp_path / "overlays")
    monkeypatch.setattr(repairs, "ARTIFACT_ROOT", tmp_path / "archive")
    monkeypatch.setattr(repairs, "run", lambda: pytest.fail("read-only check launched generator"))
    rows: list[dict[str, object]] = [
        {
            "skill_id": skill,
            "scenario_id": "test",
            "original_runtime_artifact": f"{skill}.json",
            "repaired_path": f"overlays/{skill}",
            "artifact_path": f"archive/{skill}.json",
            "original_blocking_failures": [],
            "score_percent": 100,
            "benchmark_verdict": "passed",
            "repair_action_count": 1,
        }
        for skill in ("one", "two")
    ]
    manifest = {
        "summary": {"overlay_count": 2, "passed": 2, "failed": 0, "average_score_percent": 100},
        "run_name": "sample",
        "repairs": rows,
    }
    for folder in (repairs.REPAIRED_ROOT, repairs.ARTIFACT_ROOT):
        repairs.write_json(folder / "manifest.json", manifest)
    repairs.write_json(tmp_path / "data/skills_catalog.json", [])
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/repaired-skill-readiness.md").write_text(repairs.render_manifest_doc(manifest), encoding="utf-8")
    failures = [{"artifact": row, "artifact_path": tmp_path / row["original_runtime_artifact"]} for row in rows]
    monkeypatch.setattr(repairs, "failed_runtime_artifacts", lambda: failures)
    assert repairs.main(["--check", "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert not report["ok"]
    assert [e.split(":", 1)[0] for e in report["errors"]] == ["one", "two"]
    failures[1] = failures[0]
    assert repairs.main(["--check", "--json"]) == 1
    assert "inventory" in json.loads(capsys.readouterr().out)["errors"][0]


@pytest.mark.parametrize("filename", ["create_repaired_skill_overlays.py", "qualify_markdown_links.py"])
def test_direct_cli_from_an_unrelated_directory_without_implicit_script_path(tmp_path, filename):
    # -P removes the implicit script path while retaining the runner's installed
    # dependency graph, including target-directory installations.
    script = Path(repairs.__file__).with_name(filename)
    result = subprocess.run(
        [sys.executable, "-B", "-P", str(script), "--help"],
        cwd=tmp_path,
        timeout=30,
        capture_output=True,
        check=True,
    )
    assert b"--json" in result.stdout
