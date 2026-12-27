from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import check_swe_task_overlap as overlap
import pytest
from _confirmation import publisher_digest


def test_publisher_identity_is_stable_across_views() -> None:
    raw = '["origin","café-1"]'.encode()
    assert publisher_digest("origin", "café-1") == hashlib.sha256(raw).hexdigest()
    assert publisher_digest("a", "bc") != publisher_digest("ab", "c")
    for value in ("", " ", " padded"):
        with pytest.raises(ValueError):
            publisher_digest("swe-bench", value)


def test_same_checkout_can_contain_different_issues_but_not_conflicting_sources() -> None:
    first = ("group/project", "a" * 40)
    second = ("group/other", "b" * 40)
    groups = {"a": {"one": first, "two": first}, "b": {"two": first, "three": second}}
    report = overlap.compare(groups)
    assert report["rows"] == 4 and report["distinct_ids"] == 3 and report["distinct_snapshots"] == 2
    assert report["intersections"] == [[2, 1], [1, 2]]
    groups["b"]["two"] = second
    with pytest.raises(ValueError, match="Inconsistent"):
        overlap.compare(groups)


def test_duplicate_ids_are_not_silently_removed() -> None:
    row = {"repo": "group/project", "base_commit": "a" * 40, "instance_id": "one"}
    with pytest.raises(ValueError):
        overlap.inventory([row, row])


def test_projection_and_replay_are_bound(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    row = {"repo": "group/project", "base_commit": "a" * 40, "instance_id": "one"}
    data = {
        "verified.parquet": b"first",
        "tdd-parent.parquet": b"second",
        "dataset_preparation.py": b"raise NotImplementedError",
        "id_list.txt": b"one\n",
    }
    for name, body in data.items():
        (tmp_path / name).write_bytes(body)
    lock = {n: {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()} for n, b in data.items()}
    manifest = json.dumps(lock).encode()
    (tmp_path / "sources.json").write_bytes(manifest)
    monkeypatch.setattr(overlap, "DIRECTORY", tmp_path)
    monkeypatch.setattr(overlap, "SOURCES", hashlib.sha256(manifest).hexdigest())
    inputs = []

    def read(raw: bytes, **options: Any) -> Any:
        assert options == {"columns": ["instance_id", "repo", "base_commit"], "use_threads": False}
        inputs.append(raw)
        return SimpleNamespace(to_pylist=lambda: [row])

    monkeypatch.setattr(overlap, "import_module", lambda _: SimpleNamespace(read_table=read, BufferReader=bytes))
    measured = overlap.reproduce(tmp_path)
    assert inputs == [b"first", b"second"]
    assert measured["order"] == ["verified", "tdd-verified"] and measured["distinct_ids"] == 1
    args = ["--inputs", str(tmp_path), "--check", "--json"]
    (tmp_path / "overlap.json").write_text(json.dumps(measured), encoding="utf-8")
    assert overlap.main(args) == 0
    (tmp_path / "overlap.json").write_text("{}", encoding="utf-8")
    assert overlap.main(args) == 1
    (tmp_path / "verified.parquet").write_bytes(b"first!")
    with pytest.raises(ValueError, match="Incorrect"):
        overlap.reproduce(tmp_path)
