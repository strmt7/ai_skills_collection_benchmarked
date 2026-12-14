"""Exercise the same local resource checks used by the audit and readiness tools."""

from __future__ import annotations

import json
from pathlib import Path

import audit_skill_quality as audit
import pytest
import qualify_markdown_links as qualification
from _skill_links import LinkReview, review_links


def test_commonmark_destinations_are_local_to_each_skill(tmp_path: Path) -> None:
    docs = tmp_path / "Docs"
    docs.mkdir()
    (docs / "intro (v1).md").touch()
    (docs / "notes#2.md").touch()
    text = """
[direct](Docs/intro%20(v1).md?view=raw#intro "Read me")
[decoded](Docs/notes%232.md)
[angle](<Docs/intro (v1).md>)
[case matters](docs/intro%20(v1).md)
[reference][id]
![diagram][diagram]
[missing](other(a).md)
[shortcut]

[id]: <Docs/part two.md> "Chapter"
[diagram]: images/sample.png
[shortcut]: shortcut.html
[unused]: unused.md
"""
    expected = ["Docs/part two.md", "docs/intro (v1).md", "images/sample.png", "other(a).md", "shortcut.html"]
    assert review_links(tmp_path, text) == LinkReview(expected, [])
    assert audit.missing_markdown_links(tmp_path, text) == expected


def test_outside_files_cannot_satisfy_an_individual_mirror(tmp_path: Path) -> None:
    (tmp_path / "sibling.md").touch()
    skill = tmp_path / "skill"
    skill.mkdir()
    (skill / "ok").mkdir()
    (skill / "present.md").touch()
    text = """
[local](ok/../present.md)
[missing directory](gone/../present.md)
[external](../sibling.md)
[encoded](%2e%2e/sibling.md?raw=1)
[root](/README.md)
[invalid](invalid%00name)
[not a directory](present.md/)
"""
    assert review_links(skill, text) == LinkReview(
        ["../sibling.md", "/README.md", "gone/../present.md", "invalid\x00name", "present.md/"], []
    )


def test_symbolic_links_are_not_packaged_files(tmp_path: Path) -> None:
    original = tmp_path / "real"
    original.mkdir()
    (original / "reference").touch()
    try:
        (tmp_path / "alias").symlink_to(original, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"Cannot create a directory link on this host: {error}")
    assert review_links(tmp_path, "[guide](alias/reference)").linked == ["alias/reference"]


def test_unrelated_text_does_not_create_local_dependencies(tmp_path: Path) -> None:
    text = r"""
[site](https://example.org/document)
[remote](//example.org/page)
[mail](mailto:user@example.org)
[anchor](#chapter)
[query](?view=raw)
[empty]()
\[literal](sample.md)

<!-- [comment](comment.md) -->
"""
    assert review_links(tmp_path, text) == LinkReview([], [])


def test_literal_candidates_survive_without_counting_a_link_twice(tmp_path: Path) -> None:
    (tmp_path / "exists").touch()
    text = """
[real](both.md) [another](both.md#title)
`[inline](literal.md)` `[one](both.md)`

    [indented](indent.md)

~~~markdown
[heading](fenced.md)
[seen](literal.md#other)
[available](exists)
[remote](https://example.org)
~~~

```python
dispatch[handler](option=value)
```
"""
    result = review_links(tmp_path, text)
    assert result == LinkReview(["both.md"], ["fenced.md", "indent.md", "literal.md", "option=value"])
    assert audit.missing_markdown_links(tmp_path, text) == [
        "both.md",
        "fenced.md",
        "indent.md",
        "literal.md",
        "option=value",
    ]


def test_current_and_relocated_audit_keep_all_targets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    rows = []
    for name in ("code-only", "mixed"):
        root = tmp_path / name
        root.mkdir()
        text = "`[placeholder](example.md)`\n\n"
        if name == "mixed":
            text += "\n".join(f"[part](other-{i}.md)" for i in range(12))
        (root / "SKILL.md").write_text(text, encoding="utf-8")
        rows.append(
            dict(
                id=name,
                name=name,
                category="Writing",
                source_repo="test/fixture",
                mirrored_path=name,
                source_path=f"{name}/SKILL.md",
                agent_ready_path=f"entry/{name}",
                has_required_frontmatter=True,
                resources={"has_agents_metadata": True},
            )
        )
    audit.write_json(tmp_path / "data/skills_catalog.json", rows)
    audit.write_json(tmp_path / "included/skills/manifest.json", rows)
    assert audit.main(["--json", "--severity", "blocking"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["summary"]["likely_non_working"] == 2
    first, second = report["skills"]
    assert first["blocking_count"] == second["blocking_count"] == 1
    [literal] = first["findings"]
    [mixed] = second["findings"]
    assert literal["code"] == "unresolved-example-target"
    assert literal["linked_targets"] == []
    assert literal["example_targets"] == mixed["example_targets"] == ["example.md"]
    assert mixed["code"] == "missing-local-link"
    assert set(mixed["linked_targets"]) == {f"other-{i}.md" for i in range(12)}
    doc = (tmp_path / audit.AUDIT_REPORT).read_text(encoding="utf-8")
    assert all(target in doc and target in mixed["detail"] for target in mixed["linked_targets"])
    assert "12 unresolved" in doc and "2 additional" in doc
    assert audit.main(["--check"]) == 0
    (tmp_path / "mixed/other-0.md").touch()
    with pytest.raises(SystemExit, match="stale"):
        audit.main(["--check"])


def test_report_preserves_source_text_without_creating_links_or_table_rows() -> None:
    assert audit.table_cell("a|b\n[c](d)<tag>") == r"a\|b \[c\](d)&lt;tag&gt;"


def test_only_rendered_image_destinations_count(tmp_path: Path) -> None:
    text = "![See [a guide](guide.md) and ![a diagram](detail.svg)](cover.png)"
    assert review_links(tmp_path, text) == LinkReview(["cover.png"], [])
    assert review_links(tmp_path, "[![cover](photo.png)](chapter.md)") == LinkReview(["chapter.md", "photo.png"], [])


def test_literal_html_anchors_and_images_are_checked_without_rendering(tmp_path: Path) -> None:
    text = """
An <a href="docs/a&amp;b.md">inline link</a>.

<div>
<IMG alt="sample" SRC='sample%20image.png'>
<a href="https://example.org">remote</a>
<!-- <img src="comment.png"> -->
</div>

~~~html
<img src="example-only.png">
~~~
"""
    assert review_links(tmp_path, text) == LinkReview(["docs/a&b.md", "sample image.png"], [])


def test_public_comparison_detects_missing_extra_and_reordered_links() -> None:
    cases = [
        {"example": 1, "markdown": "[x](one)", "html": '<a href="one">x</a>'},
        {"example": 2, "markdown": "absent", "html": '<img src="diagram.png">'},
        {"example": 3, "markdown": "[extra](two)", "html": "absent"},
        {"example": 4, "markdown": "[b](b)[a](a)", "html": '<a href="a">a</a><a href="b">b</a>'},
        {"example": 5, "markdown": "`[sample](file)`", "html": "<code>[sample](file)</code>"},
    ]
    report = qualification.compare(cases)
    assert not report["ok"]
    assert report["examples"] == 5 and report["local_destinations"] == 4
    assert [item["example"] for item in report["errors"]] == [2, 3, 4]


def test_public_comparison_requires_exact_corpus_bytes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "spec.json"
    for content in (b"[]", b" " * qualification.SIZE, b" " * (qualification.SIZE + 1)):
        path.write_bytes(content)
        assert qualification.main(["--corpus", str(path), "--json"]) == 1
        report = json.loads(capsys.readouterr().out)
        assert not report["ok"] and qualification.CORPUS in report["errors"][0]


def test_repair_qualification_tracks_supported_and_retained_syntax(tmp_path):
    examples = [
        {"example": 1, "markdown": "[x](gone.md)", "html": '<a href="gone.md">x</a>'},
        {"example": 2, "markdown": "[outer [x](a)](b)", "html": '[outer <a href="a">x</a>](b)'},
        {"example": 3, "markdown": "`[x](a)`", "html": "<code>[x](a)</code>"},
    ]
    assert qualification.compare_repairs(examples, tmp_path) == {
        "ok": True,
        "changed": 1,
        "retained": 1,
        "code_elements": 1,
        "errors": [],
    }


def test_repair_qualification_detects_content_and_accounting_errors(tmp_path, monkeypatch):
    cases = [
        {"example": 1, "markdown": "`sample`", "html": "<code>sample</code>"},
        {"example": 2, "markdown": "[x](https://example.org/a)", "html": '<a href="https://example.org/a">x</a>'},
        {"example": 3, "markdown": "[x](local)", "html": '<a href="local">x</a>'},
        {"example": 4, "markdown": "untouched", "html": "<p>untouched</p>"},
    ]

    def faulty(text, directory):
        if text == "untouched":
            return text, [{"type": "unexpected"}]
        return "modified", []

    monkeypatch.setattr(qualification, "repair_markdown_links", faulty)
    report = qualification.compare_repairs(cases, tmp_path)
    assert not report["ok"]
    first, second, third, fourth = report["errors"]
    assert "rendered code" in first["differences"]
    assert "nonlocal URLs" in second["differences"]
    assert "unrecorded edit" in third["differences"]
    assert set(fourth["differences"]) == {"repair accounting", "second pass"}
