"""Independent editor, source boundary and git-application controls."""

from __future__ import annotations

import io
import subprocess
import tarfile
from pathlib import Path

import _swebench_editor as editor
import pytest
from _muse_pair import sha256

ONE = "src/Library/Alpha.php"
TWO = "src/Library/Beta.php"
BODY = "heading\nsame\nalpha\nbeta\nsame\nout of view\n"
FILES = {ONE: BODY, TWO: "test\n"}
EXCERPTS = {ONE: ["heading\nsame\nalpha\nbeta\nsame\n"], TWO: ["test\n"]}


def change(path: str, old: str, new: str) -> bytes:
    return f"{path}\n<<<<<<< SEARCH\n{old}=======\n{new}>>>>>>> REPLACE\n".encode()


def archive(path: Path, members: list[tuple[str, bytes]], *, link: bool = False) -> str:
    with tarfile.open(path, mode="w:gz") as stream:
        for name, body in members:
            entry = tarfile.TarInfo(name)
            entry.size = len(body)
            if link:
                entry.type = tarfile.SYMTYPE
                entry.linkname = TWO
            stream.addfile(entry, io.BytesIO(body))
    return sha256(path.read_bytes())


@pytest.mark.parametrize(
    "invalid",
    [
        [],
        [(ONE, b"one\n"), (ONE, b"two\n")],
        [(ONE, b"one\r\n")],
        [(ONE, b"nul\0\n")],
        [(ONE, b"")],
        [("tests/check.php", b"no\n")],
        [("src/a/../tests/answers.php", b"no\n")],
        [("src/.git/config", b"no\n")],
    ],
)
def test_source_projection_rejects_mixed_inputs(tmp_path: Path, invalid: list[tuple[str, bytes]]) -> None:
    path = tmp_path / "input.tar.gz"
    digest = archive(path, invalid)
    with pytest.raises(ValueError):
        editor.sources(path, digest)
    assert list(tmp_path.iterdir()) == [path]


def test_projection_rejects_links_and_changed_bytes(tmp_path: Path) -> None:
    path = tmp_path / "input.tar.gz"
    digest = archive(path, [(ONE, b"alpha\n")])
    assert editor.sources(path, digest) == {ONE: "alpha\n"}
    modified = archive(path, [(ONE, b"")], link=True)
    for expected in [digest, modified]:
        with pytest.raises(ValueError):
            editor.sources(path, expected)


def test_select_is_deterministic_bounded_and_merges_contiguous_spans(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(editor, "WINDOW", 1)
    query = "seek shared"
    base = {ONE: "seek\nhidden\nshared\nshared\n", TWO: "shared\nshared\n"}
    assert editor.select(query, base)[ONE] == ["seek\n", "shared\nshared\n"]
    monkeypatch.setattr(editor, "CONTEXT_BYTES", 64)
    assert editor.select(query, base) == editor.select(query, dict(reversed(base.items()))) == {ONE: ["seek\n"]}
    with pytest.raises(ValueError):
        editor.select("unknown", base)


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b"no changes",
        b"truncated\n<<<<<<< SEARCH\n",
        change(ONE, "", "extra\n"),
        change(ONE, "same\n", "ambiguous\n"),
        change(ONE, "alpha\n", "alpha\n"),
        change(ONE, "out of view\n", "hidden\n"),
        change(ONE, "lpha\n", "not a line\n"),
        change(TWO, "test\n", "========\n=======\n"),
        change(TWO, "test\n", "nul\0\n"),
        change("src/Unknown.php", "test\n", "changed\n"),
        change("tests/Check.php", "test\n", "changed\n"),
        change(ONE, "alpha\nbeta\n", "first\n") + change(ONE, "beta\n", "second\n"),
        change(ONE, "alpha\n", "first\n") + b"commentary\n",
    ],
)
def test_reject_whole_invalid_answer_without_touching_originals(bad: bytes) -> None:
    original = FILES.copy()
    with pytest.raises(editor.InvalidEdit):
        editor.render(bad, FILES, EXCERPTS)
    assert original == FILES


def test_out_of_order_multifile_submission_round_trips_through_git(tmp_path: Path) -> None:
    reply = change(TWO, "test\n", "new\n") + change(ONE, "beta\n", "") + change(ONE, "heading\n", "a\nb\n")
    diff, edited = editor.render(reply.replace(b"\n", b"\r\n").rstrip(), FILES, EXCERPTS)
    assert edited == {ONE: b"a\nb\nsame\nalpha\nsame\nout of view\n", TWO: b"new\n"}
    assert diff.count(b"diff --git ") == 2
    for name, text in FILES.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
    subprocess.run(
        ["git", "-c", "core.autocrlf=false", "apply", "-"],
        cwd=tmp_path,
        input=diff,
        check=True,
        capture_output=True,
        timeout=15,
    )
    assert {name: (tmp_path / name).read_bytes() for name in FILES} == edited
