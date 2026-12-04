"""Check both index layouts and attribution to matching committed bytes."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest
import report_code_review_coverage as report
from validate_native_qualification_index import HISTORY, INDEX


@pytest.mark.parametrize("version", [2, 3])
def test_qualification_layouts_read_the_same_review_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: int
) -> None:
    source_digest = hashlib.sha256(b"one\ntwo\n").hexdigest()
    name = "artifacts/review.json"
    review = json.dumps(
        {"code_read_ranges": [{"path": "tools/shared.py", "sha256": source_digest, "first_line": 1, "last_line": 2}]}
    ).encode()
    reference = {"review": {"path": name, "sha256": hashlib.sha256(review).hexdigest()}}
    index = {"schema_version": version, "components": [reference]}
    inputs = {name: review}
    if version == 2:
        index["historical_reviews"] = [reference]
    else:
        history = json.dumps({"schema_version": 1, "historical_reviews": [reference]}).encode()
        index["history_sha256"] = hashlib.sha256(history).hexdigest()
        inputs[HISTORY] = history
    inputs[INDEX] = json.dumps(index).encode()
    reads = []

    def git(root: Path, operation: str, argument: str) -> bytes:
        assert root == tmp_path and operation == "show"
        commit, path = argument.split(":", 1)
        assert commit == "source"
        reads.append(path)
        return inputs[path]

    monkeypatch.setattr(report, "_git", git)
    assert report.review_ranges(tmp_path, "source") == {"tools/shared.py": [(source_digest, 1, 2)]}
    assert reads.count(name) == 1
    assert (HISTORY in reads) is (version == 3)
    if version == 3:
        inputs[HISTORY] += b"\n"
        with pytest.raises(ValueError, match="Qualification bytes differ"):
            report.review_ranges(tmp_path, "source")


def test_reviewed_alias_uses_digest_even_when_its_blob_was_already_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    oid = "a" * 40
    commit = "b" * 40
    blob = b"first\nsecond\nthird\n"
    digest = hashlib.sha256(blob).hexdigest()
    sent = io.BytesIO()

    class GitBatch:
        def __init__(self) -> None:
            self.stdin = sent
            self.stdout = io.BytesIO(f"{oid} blob {len(blob)}\n".encode() + blob + b"\n")

        def __enter__(self) -> GitBatch:
            return self

        def __exit__(self, *_: object) -> None:
            self.stdout.close()

        def wait(self, *, timeout: int) -> int:
            assert timeout == 10
            return 0

    monkeypatch.setattr(report, "_git", lambda *_: commit.encode())
    monkeypatch.setattr(
        report,
        "_tracked_objects",
        lambda *_: [("tools/first.py", "100644", "blob", oid), ("tools/reviewed.py", "100644", "blob", oid)],
    )
    monkeypatch.setattr(
        report,
        "review_ranges",
        lambda *_: {"tools/reviewed.py": [(digest, 1, 2), (digest, 2, 3), ("c" * 64, 1, 7)]},
    )
    monkeypatch.setattr(report.subprocess, "Popen", lambda *_, **__: GitBatch())
    result = report.census(commit, root=tmp_path, include_reviews=True, summary=True)
    assert result["totals"] == {
        "tracked_blobs": 2,
        "text_files": 2,
        "text_lines": 6,
        "source_files": 2,
        "source_lines": 6,
    }
    assert result["reviews"] == {"matching_files": 1, "matching_lines": 3, "fully_reviewed_files": 1}
    assert "by_directory" not in result
