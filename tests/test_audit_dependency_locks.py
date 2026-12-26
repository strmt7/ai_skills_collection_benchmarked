"""Check dependency-audit coverage independently of live advisory services."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import audit_dependency_locks as audit
import pytest

HASH = " --hash=sha256:" + "a" * 64


@pytest.fixture
def locks(tmp_path, monkeypatch):
    folder = tmp_path / "toolchains" / "sample"
    folder.mkdir(parents=True)
    (folder / "requirements-build.txt").write_text(f"sample_lib==1{HASH}\n", encoding="utf-8")
    (tmp_path / "requirements-lock.txt").write_text(
        f"# fixture\nSample.Lib[extra]==1 ; python_version < '3.10' \\\n   {HASH}\nsample-lib==2{HASH}\nother==1{HASH}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    return tmp_path


def test_markers_do_not_hide_foreign_versions_and_owners(locks):
    pins = audit.locked_versions(locks)
    assert set(pins) == {"sample-lib==1", "sample-lib==2", "other==1"}
    assert pins["sample-lib==1"].locks == {"requirements-lock.txt", "toolchains/sample/requirements-build.txt"}
    assert [set(batch) for batch in audit.batches(pins)] == [{"sample-lib==1", "other==1"}, {"sample-lib==2"}]


@pytest.mark.parametrize(
    "line",
    [
        "",
        "# empty",
        "sample==1",
        "sample>=1" + HASH,
        "sample==1.*" + HASH,
        "sample==1 --hash=sha256:abc",
        "-r other.txt",
    ],
)
def test_audit_rejects_incomplete_locks(locks, line, capsys):
    (locks / "requirements-lock.txt").write_text(line, encoding="utf-8")
    assert audit.main(["--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["ok"] and result["errors"] and result["checked"] == 0


def response(command, status, records):
    return subprocess.CompletedProcess(command, status, json.dumps({"dependencies": records}).encode())


def test_complete_audit_and_cleanup_after_a_finding(locks, monkeypatch, capsys):
    inputs = []

    def run(command, **kwargs):
        assert {"--disable-pip", "--require-hashes", "--strict"} <= set(command)
        assert "--ignore-vuln" not in command and kwargs["timeout"] > 0
        path = Path(command[-1])
        cache = Path(command[command.index("--cache-dir") + 1])
        assert cache == path.parent / "cache"
        cache.mkdir(exist_ok=True)
        (cache / "response").write_bytes(b"cached")
        inputs.append(path)
        records = []
        for line in path.read_text(encoding="utf-8").splitlines():
            assert line.endswith(HASH) and ";" not in line
            name, version = line.removesuffix(HASH).split("==")
            affected = line.startswith("sample-lib==1 ")
            issues = [{"id": "test-advisory", "fix_versions": ["2"]}] if affected else []
            records.append({"name": name, "version": version, "vulns": issues})
        return response(command, int(any(row["vulns"] for row in records)), records)

    monkeypatch.setattr(subprocess, "run", run)
    report = locks / "summary.md"
    report.write_bytes(b"Previous check\n")
    assert audit.main(["--json", "--summary", str(report)]) == 1
    text = report.read_text(encoding="utf-8")
    assert text.startswith("Previous check\n## Dependency audit")
    assert "Checked 3 distinct locked versions." in text
    assert "test-advisory" in text and "<code>2</code>" in text
    assert "requirements-lock.txt, toolchains/sample/requirements-build.txt" in text
    result = json.loads(capsys.readouterr().out)
    assert result["checked"] == 3 and not result["errors"]
    assert result["findings"] == [
        {
            "id": "test-advisory",
            "pin": "sample-lib==1",
            "fix_versions": ["2"],
            "locks": ["requirements-lock.txt", "toolchains/sample/requirements-build.txt"],
        }
    ]
    assert len(inputs) == 2 and inputs[0].parent == inputs[1].parent
    assert not inputs[0].parent.exists()


@pytest.mark.parametrize(
    "failure",
    ["missing", "extra", "duplicate", "skipped", "status", "timeout", "malformed", "bad-version", "bad-fixes", "no-id"],
)
def test_incomplete_audit_fails_but_still_checks_later_versions(locks, monkeypatch, capsys, failure):
    def run(command, **kwargs):
        if Path(command[-1]).stem == "2":
            return response(command, 0, [{"name": "sample-lib", "version": "2", "vulns": []}])
        if failure == "timeout":
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])
        if failure == "malformed":
            return subprocess.CompletedProcess(command, 1, b"not-json")
        rows: list[dict[str, object]] = [
            {"name": name, "version": "1", "vulns": []} for name in ("other", "sample-lib")
        ]
        if failure == "missing":
            rows.pop()
        elif failure == "extra":
            rows.append({"name": "unexpected", "version": "1", "vulns": []})
        elif failure == "duplicate":
            rows.append(rows[0])
        elif failure == "skipped":
            rows[0]["skip_reason"] = "fixture"
        elif failure == "bad-version":
            rows[0]["version"] = None
        elif failure == "bad-fixes":
            rows[0]["vulns"] = [{"id": "test", "fix_versions": "2"}]
        elif failure == "no-id":
            rows[0]["vulns"] = [{"id": " ", "fix_versions": []}]
        return response(command, int(failure in {"status", "bad-fixes", "no-id"}), rows)

    monkeypatch.setattr(subprocess, "run", run)
    report = locks / "summary.md"
    assert audit.main(["--json", "--summary", str(report)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["checked"] == 1 and len(result["errors"]) == 1 and not result["ok"]
    if failure in {"bad-fixes", "no-id"}:
        assert "Malformed advisory" in result["errors"][0]
    text = report.read_text(encoding="utf-8")
    assert "Incomplete audit" in text and "No known advisories" not in text and str(locks) not in text


def test_summary_preserves_unfixed_findings_in_incomplete_results():
    issue = {"pin": "sample==1", "id": "test|id\n<x>", "fix_versions": [], "locks": ["requirements-lock.txt"]}
    text = audit.summary(2, [issue], incomplete=True)
    assert "Incomplete audit" in text and "None listed" in text
    assert "test&#124;id &lt;x&gt;" in text and "requirements-lock.txt" in text
    assert "No known advisories" not in text


def test_unwritable_summary_fails_without_losing_audit_status(locks, monkeypatch, capsys):
    monkeypatch.setattr(audit, "audit_batch", lambda group, path: [])
    assert audit.main(["--json", "--summary", str(locks)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["checked"] == 3 and not result["ok"]
    assert result["errors"] == ["Could not write dependency audit summary"]


def test_clean_audit(locks, monkeypatch, capsys):
    monkeypatch.setattr(audit, "audit_batch", lambda group, path: [])
    report = locks / "summary.md"
    assert audit.main(["--summary", str(report)]) == 0
    assert "No known advisories reported." in report.read_text(encoding="utf-8")
    assert "Checked 3 distinct versions" in capsys.readouterr().out
