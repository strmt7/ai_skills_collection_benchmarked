"""Verify audit report publication leaves the paired outputs consistent."""

import errno
from pathlib import Path
from typing import Any

import audit_skill_quality as audit
import pytest

OLD_DATA = '{"before": true}\n'
OLD_REPORT = "# Previous audit\n"
NEW_REPORT = "# Current audit\n"


@pytest.fixture
def report_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    data = tmp_path / "data/skill_risk_audit.json"
    report = tmp_path / "docs/skill-risk-findings.md"
    data.parent.mkdir()
    report.parent.mkdir()
    data.write_text(OLD_DATA, encoding="utf-8")
    report.write_text(OLD_REPORT, encoding="utf-8")
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    monkeypatch.setattr(audit, "run", lambda: {"current": True})
    monkeypatch.setattr(audit, "render_report", lambda _: NEW_REPORT)
    return data, report


def test_audit_writes_the_existing_json_and_markdown_formats(report_paths: tuple[Path, Path]) -> None:
    data, report = report_paths
    assert audit.main(["--json"]) == 0
    assert data.read_text(encoding="utf-8") == '{\n  "current": true\n}\n'
    assert report.read_text(encoding="utf-8") == NEW_REPORT
    assert audit.main(["--check", "--json"]) == 0


def test_report_write_error_preserves_both_current_outputs(
    report_paths: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    data, report = report_paths
    write_text = Path.write_text

    def fail_report(
        path: Path, data: str, encoding: str | None = None, errors: str | None = None, newline: str | None = None
    ) -> int:
        if path.name == report.name:
            raise OSError("audit report could not be written")
        return write_text(path, data, encoding=encoding, errors=errors, newline=newline)

    monkeypatch.setattr(Path, "write_text", fail_report)
    with pytest.raises(OSError, match="audit report could not be written"):
        audit.main(["--json"])
    assert data.read_text(encoding="utf-8") == OLD_DATA
    assert report.read_text(encoding="utf-8") == OLD_REPORT


def test_failed_report_install_rolls_back_both_outputs(
    report_paths: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    data, report = report_paths
    rename = Path.rename

    def fail_report_install(path: Path, target: str | Path) -> Path:
        if Path(target) == report and path.parent.parent.name == "generated":
            raise OSError("audit report could not be installed")
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", fail_report_install)
    with pytest.raises(OSError, match="audit report could not be installed"):
        audit.main(["--json"])
    assert data.read_text(encoding="utf-8") == OLD_DATA
    assert report.read_text(encoding="utf-8") == OLD_REPORT
    assert not (data.parents[1] / ".venv/generation-staging/publication.lock").exists()


def test_audit_destination_directory_preserves_the_other_report(report_paths: tuple[Path, Path]) -> None:
    data, report = report_paths
    report.unlink()
    report.mkdir()
    note = report / "operator-notes.txt"
    note.write_text("previous contents", encoding="utf-8")
    with pytest.raises(IsADirectoryError) as error:
        audit.main(["--json"])
    assert error.value.errno == errno.EISDIR
    assert error.value.filename == str(report)
    assert data.read_text(encoding="utf-8") == OLD_DATA
    assert note.read_text(encoding="utf-8") == "previous contents"


def test_audit_does_not_replace_a_directory_created_before_staging(
    report_paths: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    data, report = report_paths
    prepare = audit.publication.prepare
    note = report / "operator-notes.txt"

    def prepare_with_directory(*args: Any, **kwargs: Any) -> Any:
        report.unlink()
        report.mkdir()
        note.write_text("operator contents", encoding="utf-8")
        return prepare(*args, **kwargs)

    monkeypatch.setattr(audit.publication, "prepare", prepare_with_directory)
    with pytest.raises(IsADirectoryError) as error:
        audit.main(["--json"])
    assert error.value.errno == errno.EISDIR
    assert error.value.filename == str(report)
    assert data.read_text(encoding="utf-8") == OLD_DATA
    assert note.read_text(encoding="utf-8") == "operator contents"
