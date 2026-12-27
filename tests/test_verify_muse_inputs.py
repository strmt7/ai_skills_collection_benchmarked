"""Check user-message reconstruction without shipping benchmark data."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest
import verify_muse_inputs as verify


def test_digest_binds_both_conditions_and_order() -> None:
    tasks = [("one", False), ("twó", True)]
    guide = b"guide\n"
    expected = [
        ["default", "one"],
        ["collection", "guide\n\n\none"],
        ["collection", "guide\n\n\ntwó"],
        ["default", "twó"],
    ]
    rows = [[arm, hashlib.sha256(text.encode()).hexdigest()] for arm, text in expected]
    digest = hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
    assert verify.fingerprint(tasks, guide) == digest
    assert verify.fingerprint(tasks[::-1], guide) != digest
    assert verify.fingerprint(tasks, guide.strip()) != digest
    assert verify.fingerprint([("one", True), ("twó", True)], guide) != digest
    assert verify.fingerprint(tasks * 2, guide) != digest


def test_complete_split_and_changed_delivery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [json.dumps({"id": i, "problem": f"text {i}", "answer": i + 1}) for i in range(30)]
    config = b'doc_to_text: "Question: {{problem}}\\nAnswer:"\n'
    assets = {"test.jsonl": "\n".join(rows).encode(), "aime25.yaml": config}
    for path, body in assets.items():
        (tmp_path / path).write_bytes(body)
    monkeypatch.setattr(verify.math, "FILES", {k: verify.sha256(v) for k, v in assets.items()})
    tasks, guide = verify.inputs("aime25", tmp_path)
    assert tasks == [(f"Question: text {i}\nAnswer:", i % 2 == 1) for i in range(30)]
    opts = ["--assets", str(tmp_path), "--study", "aime25", "--json"]
    assert verify.main(opts) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
    digest = verify.fingerprint(tasks, guide)
    monkeypatch.setitem(verify.EXPECTED, "aime25", digest)
    assert verify.main(opts) == 0
    assert json.loads(capsys.readouterr().out)["messages_sha256"] == digest
    (tmp_path / "test.jsonl").write_text("\n".join(rows[::-1]), encoding="utf-8")
    assert verify.main(opts) == 1


def test_identical_questions_cannot_hide_a_changed_publisher_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = b'doc_to_text: "Question: {{problem}}\\nAnswer:"\n'
    (tmp_path / "aime25.yaml").write_bytes(config)
    monkeypatch.setitem(verify.math.FILES, "aime25.yaml", verify.sha256(config))
    for offset in (1, 0):
        body = b"\n".join(
            json.dumps({"id": i + offset, "problem": f"item {i}", "answer": i}).encode() for i in range(30)
        )
        (tmp_path / "aime2026.jsonl").write_bytes(body)
        monkeypatch.setattr(verify.math, "AIME26_SHA256", verify.sha256(body))
        if offset:
            tasks, _ = verify.inputs("aime26", tmp_path)
            assert len(tasks) == 30
        else:
            with pytest.raises(ValueError, match="Unexpected mathematics tasks"):
                verify.inputs("aime26", tmp_path)


@pytest.mark.parametrize("name", list(verify.EXPECTED))
def test_no_asset_or_machine_details(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_history(*args: object) -> bytes:
        raise subprocess.CalledProcessError(1, ["git", str(tmp_path)])

    monkeypatch.setattr(verify.coding, "historical_guide", no_history)
    assert verify.main(["--assets", str(tmp_path), "--study", name, "--json"]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
