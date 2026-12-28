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
    replay = json.loads(capsys.readouterr().out)
    assert replay["wheel_sha256"]["cp314-windows"] == windows
    assert replay["verified_wheels"] == 0
    assert planner.main([*common, "1.0.0", "--patch", str(patch)]) == 1
    assert not patch.exists()
    current = tmp_path / "current.json"
    current.write_bytes(metadata.read_bytes())
    candidate = release("2.0.0")
    metadata.write_text(json.dumps(candidate), encoding="utf-8")
    assert planner.main([*common, "2.0.0", "--check"]) == 1
    request = [*common, "2.0.0", "--patch", str(patch)]
    assert planner.main(request) == 1
    assert not patch.exists()
    inputs = ["--current-metadata", str(current), "--wheel-dir", str(tmp_path)]
    upgrade = [*request, *inputs]
    assert planner.main(upgrade) == 1
    assert not patch.exists()
    for item in candidate["urls"][:2]:
        (tmp_path / item["filename"]).write_bytes(item["filename"].encode())
    for missing in (inputs[:2], inputs[2:]):
        assert planner.main([*request, *missing]) == 1
        assert not patch.exists()
    report = tmp_path / planner.REPORT
    report.write_bytes(before[planner.REPORT].replace(windows.encode(), b"b" * 64))
    assert planner.main(upgrade) == 1
    assert not patch.exists()
    report.write_bytes(before[planner.REPORT])
    assert planner.main(upgrade) == 0
    record = json.loads(capsys.readouterr().out)
    assert record["current_metadata_sha256"] == hashlib.sha256(current.read_bytes()).hexdigest()
    assert record["verified_wheels"] == 2
    diff = patch.read_bytes()
    assert diff.count(b"+pillow==2.0.0") == 3 and diff.count(b"-pillow==1.0.0") == 3
    assert diff.count(b"+pillow==2.0.0 \\\r\n") == diff.count(b"-pillow==1.0.0 \\\r\n") == 1
    assert diff.count(b"+pillow==2.0.0 \\\n") == diff.count(b"-pillow==1.0.0 \\\n") == 1
    assert b"+other" not in diff and b"-other" not in diff and b"linux.json" not in diff
    assert planner.main(upgrade) == 1
    assert patch.read_bytes() == diff
    assert {name: (tmp_path / name).read_bytes() for name in planner.OWNERS} == before
    for version in ("0.9.0", "2.0.0"):
        metadata.write_text(json.dumps(release("0.9.0")), encoding="utf-8")
        assert planner.main([*common, version, "--patch", str(tmp_path / "wrong.patch"), *inputs]) == 1
        assert not (tmp_path / "wrong.patch").exists()


@pytest.mark.parametrize("index", [0, 1])
def test_each_platform_requires_the_matching_download(tmp_path: Path, index: int):
    data = release("1.0.0")
    for item in data["urls"][:2]:
        name = item["filename"]
        (tmp_path / name).write_bytes(name.encode())
    selected = tmp_path / data["urls"][index]["filename"]
    selected.write_bytes(b"truncated")
    with pytest.raises(ValueError, match="Wheel digest mismatch"):
        planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11"}, wheel_dir=tmp_path)
    selected.unlink()
    with pytest.raises(FileNotFoundError):
        planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11"}, wheel_dir=tmp_path)


def test_distinct_linux_variants_are_all_verified_and_shared_tags_are_ambiguous(tmp_path: Path):
    data = release("1.0.0")
    variant = "pillow-1.0.0-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"
    extra = dict(data["urls"][1], filename=variant, digests={"sha256": hashlib.sha256(variant.encode()).hexdigest()})
    data["urls"].append(extra)
    for item in data["urls"][:2]:
        name = item["filename"]
        (tmp_path / name).write_bytes(name.encode())
    with pytest.raises(FileNotFoundError):
        planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11"}, wheel_dir=tmp_path)
    (tmp_path / variant).write_bytes(variant.encode())
    _, wheels = planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11"}, wheel_dir=tmp_path)
    assert len(wheels) == 3 and extra["digests"]["sha256"] in wheels.values()
    data["urls"].reverse()
    assert planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11"})[1] == wheels
    extra["filename"] = variant.replace("2_17", "2_28")
    with pytest.raises(ValueError, match="ambiguous"):
        planner.release_hashes(data, "1.0.0", {"cp314": "3.14.11"})
