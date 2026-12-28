"""Independent controls for the shared Pillow release and candidate lock patch."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import plan_pillow_update as planner
import pytest


def release(version: str) -> dict[str, Any]:
    files = []
    for suffix in (
        "-cp314-cp314-win_amd64.whl",
        "-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl",
        ".tar.gz",
    ):
        name = f"pillow-{version}{suffix}"
        files.append(
            {
                "filename": name,
                "packagetype": "bdist_wheel" if name.endswith(".whl") else "sdist",
                "requires_python": ">=3.11",
                "yanked": False,
                "digests": {"sha256": hashlib.sha256(name.encode()).hexdigest()},
            }
        )
    return {"info": {"name": "Pillow", "version": version, "yanked": False, "requires_python": ">=3.11"}, "urls": files}


def test_current_lock_owners_and_runtime_are_consistent():
    assert {"cp313", "cp314"} <= planner.matrix(planner.ROOT).keys()
    pins = [pin for key, pin in planner.locked_versions(planner.ROOT).items() if key.startswith("pillow==")]
    assert len(pins) == 1 and pins[0].locks == planner.OWNERS
    hashes = {}
    for name in planner.OWNERS:
        text = (planner.ROOT / name).read_text(encoding="utf-8").replace("\\\n", " ")
        (record,) = [row for row in text.splitlines() if row.startswith("pillow==")]
        hashes[name] = record.split()[1:]
    assert hashes[planner.CRAWLER] == hashes[planner.REPORT]
    (native,) = hashes[planner.PRESENTATION]
    assert native in hashes[planner.REPORT]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("filename", "other-1.0.0-cp314-cp314-win_amd64.whl"),
        ("filename", "pillow-1.0.0-cp314-cp314t-win_amd64.whl"),
        ("filename", "pillow-1.0.0-cp314-cp314-win_arm64.whl"),
        ("digests", {"sha256": "a" * 63}),
        ("requires_python", ">=3.15"),
        ("yanked", True),
        ("packagetype", "egg"),
    ],
)
def test_wrong_release_file_cannot_qualify(field, value):
    data = release("1.0.0")
    data["urls"][0][field] = value
    with pytest.raises(ValueError):
        planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11"})


@pytest.mark.parametrize("version", ["1.0.0", "1.0.0rc1", "1.0.0+local"])
def test_unexpected_release_rejected(version):
    data = release(version)
    if version == "1.0.0":
        data["info"]["yanked"] = True
    with pytest.raises(ValueError):
        planner.release_hashes(data, version, {"cp314": "3.14.11"})


def test_same_release_does_not_cover_a_new_interpreter_or_an_incomplete_inventory():
    data = release("1.0.0")
    with pytest.raises(ValueError, match="cp313"):
        planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11", "cp313": "3.13.18"})
    data["urls"].pop()
    with pytest.raises(ValueError, match="source distribution"):
        planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11"})
    data["urls"].append(data["urls"][0])
    with pytest.raises(ValueError, match="repeated"):
        planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11"})


def test_plan_only_changes_the_three_records_and_does_not_admit_a_new_runtime(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setattr(planner, "ROOT", tmp_path)
    monkeypatch.setattr(planner, "matrix", lambda root: {"cp314": "3.14.11"})
    data = release("1.0.0")
    windows, linux, source = (item["digests"]["sha256"] for item in data["urls"])
    universal = (
        "pillow==1.0.0" + "".join(" \\\n    --hash=sha256:" + h for h in sorted([windows, linux, source])) + "\n"
    )
    native = f"pillow==1.0.0 --hash=sha256:{windows}\n"
    for path in planner.OWNERS:
        lock = tmp_path / path
        lock.parent.mkdir(parents=True, exist_ok=True)
        record = native if path == planner.PRESENTATION else universal
        raw = ("# keep\n" + record + "other==1 --hash=sha256:" + "f" * 64 + "\n").encode()
        lock.write_bytes(raw.replace(b"\n", b"\r\n") if path == planner.REPORT else raw)
    before = {name: (tmp_path / name).read_bytes() for name in planner.OWNERS}
    monkeypatch.setattr(planner, "runtime_inputs", lambda root, linux_x86_64: ({}, universal.encode()))
    metadata = tmp_path / "metadata.json"
    patch = tmp_path / "update.patch"
    common = ["--json", "--metadata", str(metadata), "--version"]
    metadata.write_text(json.dumps(data), encoding="utf-8")
    assert planner.main([*common, "1.0.0", "--check"]) == 0
    assert json.loads(capsys.readouterr().out)["wheel_sha256"]["cp314-windows"] == windows
    assert planner.main([*common, "1.0.0", "--patch", str(patch)]) == 1
    assert not patch.exists()
    metadata.write_text(json.dumps(release("2.0.0")), encoding="utf-8")
    assert planner.main([*common, "2.0.0", "--check"]) == 1
    assert planner.main([*common, "2.0.0", "--patch", str(patch)]) == 0
    diff = patch.read_bytes()
    assert diff.count(b"+pillow==2.0.0") == 3 and diff.count(b"-pillow==1.0.0") == 3
    assert diff.count(b"+pillow==2.0.0 \\\r\n") == diff.count(b"-pillow==1.0.0 \\\r\n") == 1
    assert diff.count(b"+pillow==2.0.0 \\\n") == diff.count(b"-pillow==1.0.0 \\\n") == 1
    assert b"+other" not in diff and b"-other" not in diff and b"linux.json" not in diff
    assert planner.main([*common, "2.0.0", "--patch", str(patch)]) == 1
    assert patch.read_bytes() == diff
    assert {name: (tmp_path / name).read_bytes() for name in planner.OWNERS} == before
    for version in ("0.9.0", "2.0.0"):
        metadata.write_text(json.dumps(release("0.9.0")), encoding="utf-8")
        assert planner.main([*common, version, "--patch", str(tmp_path / "wrong.patch")]) == 1
        assert not (tmp_path / "wrong.patch").exists()
