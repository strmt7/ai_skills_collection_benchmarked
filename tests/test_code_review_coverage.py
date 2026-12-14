"""Check both index layouts and attribution to matching committed bytes."""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
import report_code_review_coverage as report
from validate_native_qualification_index import HISTORY, INDEX


def _fixture_git(tmp_path: Path, *args: str) -> bytes:
    return subprocess.check_output(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "core.autocrlf=false",
            "-c",
            "user.name=Review Fixture",
            "-c",
            "user.email=review-fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        timeout=30,
    )


@pytest.mark.parametrize("version", [2, 3])
def test_qualification_layouts_read_the_same_review_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: int
) -> None:
    source_digest = hashlib.sha256(b"one\ntwo\n").hexdigest()
    name = "artifacts/source review λ.json"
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
    for path, data in inputs.items():
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    object_format = "sha256" if version == 3 else "sha1"
    _fixture_git(tmp_path, "init", "-q", "--initial-branch", "main", f"--object-format={object_format}")
    _fixture_git(tmp_path, "add", ".")
    _fixture_git(tmp_path, "commit", "-qm", "Review layout")
    commit = _fixture_git(tmp_path, "rev-parse", "HEAD").decode().strip()
    read_blob = report._read_blob
    reads: list[str] = []

    def read(worker: subprocess.Popen[bytes], path: str, reference: str, *, exact_oid: bool = True) -> bytes:
        reads.append(path)
        assert reference == f"{commit}:{path}"
        return read_blob(worker, path, reference, exact_oid=exact_oid)

    with monkeypatch.context() as patch:
        patch.setattr(report, "_read_blob", read)
        (tmp_path / name).write_bytes(b"not the committed review\n")
        assert report.review_ranges(tmp_path, commit) == {"tools/shared.py": [(source_digest, 1, 2)]}
    assert reads.count(name) == 1
    assert (HISTORY in reads) is (version == 3)
    if version == 3:
        (tmp_path / HISTORY).write_bytes(inputs[HISTORY] + b"\n")
        _fixture_git(tmp_path, "add", HISTORY)
        _fixture_git(tmp_path, "commit", "-qm", "Mismatched history bytes")
        with pytest.raises(ValueError, match="Qualification bytes differ"):
            report.review_ranges(tmp_path, "HEAD")
        (tmp_path / HISTORY).write_bytes(inputs[HISTORY])
        _fixture_git(tmp_path, "add", HISTORY)
        _fixture_git(tmp_path, "rm", "-f", name)
        _fixture_git(tmp_path, "commit", "-qm", "Missing referenced review")
        with pytest.raises(ValueError, match="Git object is missing for artifacts/source review λ.json"):
            report.review_ranges(tmp_path, "HEAD")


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


@pytest.mark.parametrize("summary", [False, True])
def test_callable_census_reports_cli_sections_from_python_blobs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, summary: bool
) -> None:
    oid = "a" * 40
    commit = "b" * 40
    python = b'''def main(argv=None):
    """Run a command.

    Returns
    -------
    int
        Exit status.
    """


def build_parser():
    """Returns
    -------
    object
        Parser.
    """


class Api:
    async def lookup(self, name):
        """Args:
            name: Topic.
        Returns:
            Result.
        """

    def _private(self):
        return None
'''

    class GitBatch:
        def __init__(self) -> None:
            self.stdin = io.BytesIO()
            self.stdout = io.BytesIO(f"{oid} blob {len(python)}\n".encode() + python + b"\n")

        def __enter__(self) -> GitBatch:
            return self

        def __exit__(self, *_: object) -> None:
            self.stdout.close()

        def wait(self, *, timeout: int) -> int:
            assert timeout == 10
            return 0

    def objects(root: Path, revision: str, *prefixes: str) -> list[tuple[str, str, str, str]]:
        assert root == tmp_path and revision == commit
        assert prefixes == ("tools", "benchmarks/agent-effectiveness/graders")
        return [("tools/commands.py", "100644", "blob", oid), ("tools/link.py", "120000", "blob", "c" * 40)]

    monkeypatch.setattr(report, "_git", lambda *_: commit.encode())
    monkeypatch.setattr(report, "_tracked_objects", objects)
    monkeypatch.setattr(report.subprocess, "Popen", lambda *_, **__: GitBatch())
    result = report.callable_census(commit, root=tmp_path, summary=summary)

    assert result["baseline_revision"] == commit
    assert result["tracked_python_files"] == result["entrypoint_modules"] == result["missing_entrypoints"] == 1
    assert result["main_or_parser_contracts"] == 2
    assert result["callable_contract_counts"] == {
        "public_callables": 3,
        "with_docstrings": 3,
        "with_parameter_section": 1,
        "with_return_or_yield_section": 3,
    }
    key = "entrypoints_missing_applicable_sections"
    if summary:
        assert key not in result
    else:
        assert result[key] == ["tools/commands.py:main"]


def test_review_gaps_page_uses_literal_committed_sources_and_matching_ranges(tmp_path: Path) -> None:
    scope = "tools[portable]"
    first, complete, last = (f"{scope}/{name}.py" for name in ("a", "b", "c"))
    guide = f"{scope}/notes.md"
    blob = b"first\nsecond\nthird\nfourth\nfifth\nsixth"
    digest = hashlib.sha256(blob).hexdigest()
    review_path = "artifacts/review.json"
    review = json.dumps(
        {
            "code_read_ranges": [
                {"path": first, "sha256": digest, "first_line": 3, "last_line": 4},
                {"path": first, "sha256": digest, "first_line": 2, "last_line": 3},
                {"path": first, "sha256": "0" * 64, "first_line": 1, "last_line": 6},
                {"path": complete, "sha256": digest, "first_line": 1, "last_line": 6},
                {"path": guide, "sha256": digest, "first_line": 2, "last_line": 5},
            ]
        }
    ).encode()
    index = json.dumps(
        {
            "schema_version": 2,
            "components": [{"review": {"path": review_path, "sha256": hashlib.sha256(review).hexdigest()}}],
            "historical_reviews": [],
        }
    ).encode()
    for name, data in {
        first: blob,
        complete: blob,
        last: blob,
        f"{scope}/empty.py": b"",
        f"{scope}/binary.py": b"\x00",
        guide: blob,
        f"{scope}/other.pdf": b"%PDF-1.6\n\x00",
        "toolsp/unrelated.py": blob,
        review_path: review,
        INDEX: index,
    }.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    _fixture_git(tmp_path, "init", "-q", "--initial-branch", "main")
    _fixture_git(tmp_path, "add", ".")
    _fixture_git(tmp_path, "commit", "-qm", "Review fixture")
    commit = _fixture_git(tmp_path, "rev-parse", "HEAD").decode().strip()
    oid = _fixture_git(tmp_path, "rev-parse", f"{commit}:{first}").decode().strip()
    (tmp_path / first).write_bytes(b"workspace edits cannot change the report\n")
    (tmp_path / guide).write_bytes(b"Uncommitted guide text.\n")

    queue = report.census(commit, root=tmp_path, review_queue=True)
    by_name = {r["path"]: r for r in queue["files"]}
    assert len(by_name) == queue["totals"]["tracked_blobs"]
    assert by_name[first]["sha256"] == digest
    assert by_name[first]["unreviewed_ranges"] == [[1, 1], [5, 6]]
    assert by_name[complete]["unreviewed_ranges"] == []
    assert by_name[last]["unreviewed_ranges"] == [[1, 6]]
    assert by_name[guide]["unreviewed_ranges"] == [[1, 1], [6, 6]]
    assert by_name[f"{scope}/empty.py"]["unreviewed_ranges"] == []
    assert by_name[f"{scope}/binary.py"]["unreviewed_ranges"] is None
    assert by_name[f"{scope}/binary.py"]["sha256"] == hashlib.sha256(b"\x00").hexdigest()
    assert queue["reviews"]["breakdown"]["recognized_source"]["matching_lines"] == 9
    assert queue["reviews"]["breakdown"]["other_text"]["matching_lines"] == 4
    page = report.review_gaps(commit, scope, root=tmp_path, limit=1)
    assert page == {
        "schema_version": 1,
        "baseline_revision": commit,
        "scope": scope,
        "files": [
            {"path": first, "git_blob": oid, "sha256": digest, "lines": 6, "unreviewed_ranges": [[1, 1], [5, 6]]}
        ],
        "next_after": first,
    }
    next_page = report.review_gaps(commit, scope, root=tmp_path, limit=1, after=page["next_after"])
    assert next_page["next_after"] is None
    assert [(row["path"], row["unreviewed_ranges"]) for row in next_page["files"]] == [(last, [[1, 6]])]
    assert report.review_gaps(commit, complete, root=tmp_path)["files"] == []
    assert report.review_gaps(commit, guide, root=tmp_path)["files"] == []

    text_page = report.review_gaps(commit, scope, root=tmp_path, limit=1, after=last, include_other_text=True)
    assert text_page["include_other_text"] is True
    assert text_page["next_after"] is None
    assert text_page["files"] == [
        {"path": guide, "git_blob": oid, "sha256": digest, "lines": 6, "unreviewed_ranges": [[1, 1], [6, 6]]}
    ]
    assert report.review_gaps(commit, scope, root=tmp_path, after=guide, include_other_text=True)["files"] == []
    with pytest.raises(ValueError, match="cursor is outside"):
        report.review_gaps(commit, scope, root=tmp_path, after="toolsp/unrelated.py")
    with pytest.raises(ValueError, match="path is absent"):
        report.review_gaps(commit, f"{scope}/missing.py", root=tmp_path)
    for cursor in (
        f"{scope}/missing.py",
        complete,
        f"{scope}/empty.py",
        f"{scope}/binary.py",
        f"{scope}/notes.md",
        scope,
    ):
        with pytest.raises(ValueError, match="cursor is not an uncovered source file"):
            report.review_gaps(commit, scope, root=tmp_path, after=cursor)


def test_review_breakdown_separates_recognized_source_from_other_text(tmp_path: Path) -> None:
    blob = b"first\nsecond\nthird\n"
    digest = hashlib.sha256(blob).hexdigest()
    reviewed = json.dumps(
        {
            "code_read_ranges": [
                {"path": "tools/example.py", "sha256": digest, "first_line": 1, "last_line": 3},
                {"path": "docs/example.md", "sha256": digest, "first_line": 1, "last_line": 2},
            ]
        }
    ).encode()
    review_path = "artifacts/review.json"
    index = json.dumps(
        {
            "schema_version": 2,
            "components": [{"review": {"path": review_path, "sha256": hashlib.sha256(reviewed).hexdigest()}}],
            "historical_reviews": [],
        }
    ).encode()
    for name, raw in {"tools/example.py": blob, "docs/example.md": blob, review_path: reviewed, INDEX: index}.items():
        output = tmp_path / name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(raw)
    _fixture_git(tmp_path, "init", "-q", "--initial-branch", "main")
    _fixture_git(tmp_path, "add", ".")
    _fixture_git(tmp_path, "commit", "-qm", "Review scope fixture")
    commit = _fixture_git(tmp_path, "rev-parse", "HEAD").decode().strip()

    default = report.census(commit, root=tmp_path, include_reviews=True, summary=True)
    expanded = report.census(commit, root=tmp_path, include_reviews=True, summary=True, review_breakdown=True)
    assert expanded["reviews"].pop("breakdown") == {
        "recognized_source": {"matching_files": 1, "matching_lines": 3, "fully_reviewed_files": 1},
        "other_text": {"matching_files": 1, "matching_lines": 2, "fully_reviewed_files": 0},
    }
    assert expanded == default
    with pytest.raises(ValueError, match="requires matching review counts"):
        report.census(commit, root=tmp_path, review_breakdown=True)


@pytest.mark.parametrize(
    ("payload", "lines"),
    [
        (b"", 0),
        (b"\n", 1),
        ("Ω\n🧪\nend".encode(), 3),
        (b"partial\xe2\x82", None),
        (b"\x00\nstill hashed", None),
        (b"\xffinvalid\n", None),
    ],
)
def test_streamed_measurement_is_independent_of_chunk_boundaries(payload: bytes, lines: int | None) -> None:
    for size in (1, 2, 5, 256 * 1024):
        for fingerprint in (True, False):
            chunks = (payload[i : i + size] for i in range(0, len(payload), size))
            expected = hashlib.sha256(payload).hexdigest() if fingerprint else ""
            assert report._measure(chunks, fingerprint=fingerprint) == (len(payload), lines, expected)


def test_git_batch_drains_large_binary_before_following_text() -> None:
    payload = b"\x00" + b"x" * 300_000
    framed = b"a blob 300001\n" + payload + b"\nb blob 3\nabc\n"
    worker = cast(subprocess.Popen[bytes], SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(framed)))
    assert report._measure(report._blob_chunks(worker, "file", "a"), fingerprint=True) == (
        len(payload),
        None,
        hashlib.sha256(payload).hexdigest(),
    )
    assert report._read_blob(worker, "next", "b") == b"abc"


@pytest.mark.parametrize("framed", [b"a blob 3\nab", b"a blob 3\nabc!", b"b blob 2\nab\n"])
def test_framing_errors_cannot_yield_a_completed_measurement(framed: bytes) -> None:
    worker = cast(subprocess.Popen[bytes], SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(framed)))
    with pytest.raises(ValueError):
        report._measure(report._blob_chunks(worker, "file", "a"), fingerprint=True)


@pytest.mark.parametrize("flag", ["--summary", "--files", "--review-breakdown", "--reviewed", "--callable-contracts"])
def test_review_queue_rejects_conflicting_reports(flag: str) -> None:
    with pytest.raises(SystemExit) as exc:
        report.main(["--review-queue", flag])
    assert exc.value.code == 2
