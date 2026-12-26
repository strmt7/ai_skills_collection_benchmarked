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
    assert audit.main(["--json"]) == 1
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
    assert len(inputs) == 2 and not any(path.parent.exists() for path in inputs)


@pytest.mark.parametrize("failure", ["missing", "extra", "duplicate", "skipped", "status", "timeout", "malformed"])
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
        return response(command, int(failure == "status"), rows)

    monkeypatch.setattr(subprocess, "run", run)
    assert audit.main(["--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["checked"] == 1 and len(result["errors"]) == 1 and not result["ok"]


def test_clean_audit(locks, monkeypatch, capsys):
    monkeypatch.setattr(audit, "audit_batch", lambda group, path: [])
    assert audit.main([]) == 0
    assert "Checked 3 distinct versions" in capsys.readouterr().out
