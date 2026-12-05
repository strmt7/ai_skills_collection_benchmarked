"""Verify retained Markdown report cell and CLI contracts."""

import pytest
import report_local_markdown_link_failures as links


def test_table_cell_normalizes_all_line_endings():
    assert links.table_cell("one\r\ntwo\rthree\nfour") == "one two three four"


def test_render_report_preserves_backticks_and_line_boundaries(monkeypatch, tmp_path):
    artifact = {
        "skill_id": "example",
        "runner": {"batch_name": "batch"},
    }
    result = {
        "outputs": {
            "checks": [
                {"name": "local_markdown_links_resolve", "passed": False, "evidence": ["path`name\r\nnext|item"]}
            ]
        }
    }
    monkeypatch.setattr(links, "ROOT", tmp_path)
    monkeypatch.setattr(links, "iter_runtime_results", lambda: [(tmp_path / "artifact.json", artifact, result)])
    report = links.render_report()
    rows = [line for line in report.splitlines() if line.startswith("|")]
    assert len(rows) == 3
    assert rows[-1] == "| `` path`name next\\|item `` | 1 | batch | `example` | `artifact.json` |"


@pytest.mark.parametrize("target, expected", [(" path ", "`  path  `"), ("", "")])
def test_render_report_preserves_whitespace_or_empty_target(monkeypatch, tmp_path, target, expected):
    artifact = {"skill_id": "example", "runner": {"batch_name": "batch"}}
    result = {"outputs": {"checks": [{"name": "local_markdown_links_resolve", "passed": False, "evidence": [target]}]}}
    monkeypatch.setattr(links, "ROOT", tmp_path)
    monkeypatch.setattr(links, "iter_runtime_results", lambda: [(tmp_path / "artifact.json", artifact, result)])
    report = links.render_report()
    assert f"| {expected} | 1 | batch | `example` | `artifact.json` |" in report.splitlines()


def test_report_modes_are_mutually_exclusive(monkeypatch):
    def unexpected_read():
        pytest.fail("ambiguous command reached report generation")

    monkeypatch.setattr(links, "render_report", unexpected_read)
    with pytest.raises(SystemExit) as error:
        links.main(["--check", "--stdout"])
    assert error.value.code == 2
