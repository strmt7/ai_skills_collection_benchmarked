"""The offline test suite checks allocation and source bindings. Native replay is an independent check."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "artifacts/external-benchmark-integrations/swe-multilingual-v1"
SCRIPT = ROOT / "reproduce.py"
spec = importlib.util.spec_from_file_location("swe_multilingual", SCRIPT)
assert spec is not None and spec.loader is not None
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)


def test_publisher_controls_and_scope() -> None:
    evidence = json.loads((ROOT / "source-observations.json").read_bytes())
    for name, key in (
        ("reproduce.py", "control_sha256"),
        ("result.json", "result_sha256"),
        ("linux-amd64.txt", "images_sha256"),
    ):
        canonical = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(canonical).hexdigest() == evidence[key]
    result = json.loads((ROOT / "result.json").read_bytes())
    assert result["executed_tests"] is False and result["model_invocations"] == 0
    assert result["dataset_revision"] == evidence["source_revision"] == control.REVISION
    assert result["harness_sources_sha256"] == control.WHEEL_SOURCES
    assert result["parquet_sha256"] == control.PARQUET
    totals, groups = result["totals"], result["groups"]
    assert sum(group["tasks"] for group in groups.values()) == totals["specifications"] == 300
    assert sum(group["repositories"] for group in groups.values()) == 41
    assert sum(group["multiple_reference_file_headers"] for group in groups.values()) == 111
    checked = result["status_map_controls"]
    assert (
        checked["no_results"] == checked["all_pass"] == checked["one_fix_missing"] == checked["one_fix_skipped"] == 300
    )
    assert checked["one_regression"] == checked["one_regression_skipped"] == 300 - totals["without_regression_cases"]
    assert sum(checked.values()) == 1748
    references = (ROOT / "linux-amd64.txt").read_text(encoding="ascii").splitlines()
    assert len(set(references)) == totals["images_with_latest_tag"] == 300
    assert references == sorted(references)
    tasks = {str(i): ref.split("@")[0] + ":latest" for i, ref in enumerate(references)}
    assert control.image_bindings(tasks, references, None) == control.fingerprint(
        dict(zip(tasks, references, strict=True))
    )


def test_image_mapping_uses_platform_digest_and_original_task(tmp_path: Path) -> None:
    digest = "sha256:" + "a" * 64
    other = "sha256:" + "b" * 64
    linux = dict(os="linux", architecture="amd64", digest=digest, status="active")
    attestation = dict(os="unknown", architecture="unknown", digest=other, status="active")
    tag = dict(name="latest", digest=other, tag_status="active", images=[attestation, linux])
    tasks = {"case": "swebench/image:latest"}
    refs = ["swebench/image@" + digest]
    (tmp_path / "image.json").write_text(json.dumps(tag), encoding="utf-8")
    assert control.image_bindings(tasks, refs, tmp_path) == control.fingerprint({"case": refs[0]})
    for invalid in [
        [],
        refs * 2,
        ["swebench/image:latest"],
        ["swebench/image@" + other],
        ["swebench/different@" + digest],
    ]:
        with pytest.raises(ValueError):
            control.image_bindings(tasks, invalid, tmp_path)
    for images in [[attestation], [linux, linux], [{**linux, "status": "inactive"}], [{**linux, "digest": "bad"}]]:
        with pytest.raises(ValueError):
            control.manifest({**tag, "images": images})


def test_reassigning_an_image_changes_the_commitment() -> None:
    refs = ["swebench/first@sha256:" + "a" * 64, "swebench/second@sha256:" + "b" * 64]
    tasks = {"one": "swebench/first:latest", "two": "swebench/second:latest"}
    swapped = {"two": tasks["one"], "one": tasks["two"]}
    assert control.image_bindings(tasks, refs, None) != control.image_bindings(swapped, refs, None)


def test_reserve_whole_repositories_before_inspecting_cases() -> None:
    rows = [(f"project/{i}", f"case-{i}-{j}", str(i)) for i in range(12) for j in range(3)]
    groups = control.allocate(rows)
    assert groups == control.allocate(rows[::-1])
    assert len(groups["development"]) == 12 and len(groups["holdout"]) == 24
    assert sorted(groups["development"] + groups["holdout"]) == sorted(key for _, key, _ in rows)
    development = {repo for repo, key, _ in rows if key in groups["development"]}
    held_out = {repo for repo, key, _ in rows if key in groups["holdout"]}
    assert development.isdisjoint(held_out)
    assert len(development) == 4 and len(held_out) == 8
    with pytest.raises(ValueError):
        control.allocate([*rows, ("another/repo", "case-0-0", "new")])


def test_wrong_dataset_fails_before_optional_import(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    dataset = tmp_path / "confidential.parquet"
    dataset.write_bytes(b"invalid")
    assert control.main(["--parquet", str(dataset), "--json", "--check"]) == 1
    text = capsys.readouterr().out
    assert "confidential" not in text and json.loads(text)["ok"] is False
