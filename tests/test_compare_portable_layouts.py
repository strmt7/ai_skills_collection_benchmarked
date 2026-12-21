"""Exercise parity checks on downloaded, independently serialized previews."""

import json
from pathlib import Path

import compare_portable_layouts as parity
import pytest
import yaml

TREE = "a" * 40


@pytest.fixture
def reports(tmp_path: Path) -> Path:
    for host in ("Linux", "Windows"):
        folder = tmp_path / f"layouts-{host}"
        folder.mkdir()
        for index, name in enumerate(("direct", "inline", "library")):
            data: dict[str, object] = {
                "scope": "maintained_layout",
                "collection_tree": TREE,
                "layout": "library" if name == "library" else "direct",
                "linux_cocoindex": name == "library",
                "manifest_sha256": str(index) * 64,
                "skills": 1,
                "files": 4,
                "checkout_targets": 0,
                "checkout_only_ids": [],
                "preview_uncompressed_bytes": 110,
                "uncompressed_bytes": 112,
            }
            if name == "inline":
                data["inline"] = True
            text = json.dumps(data, sort_keys=host == "Windows")
            (folder / f"{name}.json").write_bytes(text.encode() + (b"\r\n" if host == "Windows" else b"\n"))
    return tmp_path


def test_compare_cli(reports: Path, capsys: pytest.CaptureFixture[str]) -> None:
    args = [str(reports), "--tree", TREE, "--json"]
    assert parity.main(args) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    (reports / "layouts-Linux/direct.json").unlink()
    (reports / "layouts-Windows/library.json").write_bytes(b"")
    assert parity.main(args) == 1
    errors = json.loads(capsys.readouterr().out)["errors"]
    assert [error.split(":")[0] for error in errors] == ["Linux/direct", "Windows/library"]


@pytest.mark.parametrize("key", ["manifest_sha256", "files", "preview_uncompressed_bytes", "uncompressed_bytes"])
def test_one_host_drift(reports: Path, key: str) -> None:
    path = reports / "layouts-Windows/library.json"
    report = json.loads(path.read_bytes())
    report[key] = "f" * 64 if key == "manifest_sha256" else report[key] + 1
    path.write_text(json.dumps(report), encoding="utf-8")
    assert any(f"library/{key}" in error for error in parity.compare(reports, TREE))


@pytest.mark.parametrize(
    ("key", "invalid"),
    [
        ("inline", 1),
        ("layout", "library"),
        ("skills", True),
        ("files", 0),
        ("checkout_only_ids", ["duplicate", "duplicate"]),
        ("checkout_only_ids", [False]),
        ("linux_cocoindex", True),
        ("collection_tree", "b" * 40),
        ("manifest_sha256", "x" * 64),
        ("manifest_sha256", "0" * 64),
    ],
)
def test_matching_bad_evidence_fails(reports: Path, key: str, invalid: object) -> None:
    for path in reports.glob("*/inline.json"):
        data = json.loads(path.read_bytes())
        data[key] = invalid
        path.write_text(json.dumps(data), encoding="utf-8")
    assert len(parity.compare(reports, TREE)) == 2


def test_ambiguous_evidence(reports: Path) -> None:
    path = reports / "layouts-Linux/direct.json"
    path.write_bytes(b'{"skills":1,' + path.read_bytes()[1:])
    (reports / "layouts-Windows/direct.json").write_bytes(b"{}")
    assert len(parity.compare(reports, TREE)) == 2
    assert parity.compare(reports, "")


def test_matching_runtime_lanes() -> None:
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/offline-validation.yml"
    jobs = yaml.safe_load(workflow.read_bytes())["jobs"]
    producer = jobs["validate"]
    matrix = producer["strategy"]["matrix"]
    lanes = [row for row in matrix["include"] if row.get("compare-layouts")]
    assert sorted(row["os"] for row in lanes) == ["ubuntu-latest", "windows-latest"]
    assert {row["python-version"] for row in lanes} == {matrix["python-version"][-1]}
    upload = next(step for step in producer["steps"] if step.get("name") == "Upload portable previews")
    assert upload["if"] == "matrix.compare-layouts"
    assert upload["with"]["name"] == "layouts-${{ runner.os }}"
    consumer = jobs["portable-parity"]
    assert consumer["needs"] == "validate"
    download = next(step for step in consumer["steps"] if step.get("uses", "").startswith("actions/download-artifact@"))
    assert download["with"]["pattern"] == "layouts-*"
    assert not download["with"].get("merge-multiple")
    assert "tools/compare_portable_layouts.py" in consumer["steps"][-1]["run"]
