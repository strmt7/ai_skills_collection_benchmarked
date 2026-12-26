"""Synthetic AIME 2026 requests exercise the public fingerprint and private audit without inference."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import _muse_pair as paired
import audit_muse_isolation as audit
import muse_aime as study
import pytest
import verify_muse_inputs as verify

GUIDED_FIRST = {0, 3, 5, 6, 8, 9, 10, 14, 18, 19, 20, 21, 22, 23, 24}
SETTINGS = {"model": "example", "reasoning_effort": "xhigh", "stream": False, "max_tokens": 4096}


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def compact(value: object, *, sort_keys: bool = True) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=sort_keys).encode()


def record(root: Path, position: int, request: bytes, plan_hash: str, tokens: int) -> None:
    message = {"role": "assistant", "content": "private-reply" if position else "READY"}
    response = compact(
        {
            "id": f"private-{position}",
            "model": "example",
            "choices": [{"message": message, "finish_reason": "stop"}],
            "usage": {
                "prompt_tokens": tokens,
                "prompt_tokens_details": {"cached_tokens": 3},
                "completion_tokens": 1,
                "total_tokens": tokens + 1,
            },
            "timings": {"cache_n": 3, "prompt_n": tokens - 3, "predicted_n": 1},
        }
    )
    meta = {
        "position": position,
        "resolved": "example",
        "profile_revision": "private-revision",
        "start": f"2026-01-01T12:{position // 60:02}:{position % 60:02}+00:00",
        "request_sha256": digest(request),
        "response_sha256": digest(response),
        "plan_sha256": plan_hash,
    }
    (root / f"{position:03}.response.json").write_bytes(response)
    (root / f"{position:03}.meta.json").write_bytes(compact(meta))


@pytest.fixture
def followup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    rows = [compact({"id": i, "problem": f"synthetic π {i}", "answer": 100 + i}) for i in range(30)]
    split = b"\n".join(rows)
    assets = {
        "aime25.yaml": b'doc_to_text: "Question: {{problem}}\\nAnswer:"\n',
        "utils.py": b"def process_results(row, a):\n return {'exact_match': int(a == [str(row['answer'])])}\n",
    }
    for name, body in assets.items():
        (tmp_path / name).write_bytes(body)
    (tmp_path / "aime2026.jsonl").write_bytes(split)
    pins = {name: digest(body) for name, body in assets.items()}
    monkeypatch.setattr(study, "FILES", {**pins, "test.jsonl": digest(b"other split")})
    monkeypatch.setattr(study, "AIME26_SHA256", digest(split))
    monkeypatch.setattr(paired, "MODEL_SHA256", digest(b"example"))
    model = tmp_path / "model"
    model.write_bytes(b"example")
    folder = tmp_path / "frozen"
    args = ["--study", "aime26", "--assets", str(tmp_path), "--directory", str(folder)]
    receipt = study.run(study.build_parser().parse_args([*args, "freeze", "--model-file", str(model)]))
    raw = (folder / "plan.json").read_bytes()
    plan_hash = digest(raw)
    assert receipt["plan_sha256"] == plan_hash and receipt["requests"] == 60
    plan = json.loads(raw)
    assert plan["task"] == "aime26" and len(plan["schedule"]) == 60

    control = {**SETTINGS, "messages": [{"role": "user", "content": "Reply with the single word READY."}]}
    record(tmp_path, 0, compact(control, sort_keys=False), plan_hash, 8)
    guide = study.SKILL.read_bytes().decode()
    sequence: list[list[str]] = []
    for i in range(30):
        prompt = (
            f"Question: synthetic π {i}\n"
            "Return only the final integer in ASCII digits with no leading zeros, explanation or markup.\nAnswer:"
        )
        for arm in ("collection", "default") if i in GUIDED_FIRST else ("default", "collection"):
            content = guide + "\n\n" + prompt if arm == "collection" else prompt
            request = compact({**SETTINGS, "messages": [{"role": "user", "content": content}]})
            slot = plan["schedule"][len(sequence)]
            sequence.append([arm, digest(content.encode())])
            n = len(sequence)
            assert (slot["position"], slot["row"], slot["condition"]) == (n, i, arm)
            assert slot["request_sha256"] == digest(request)
            assert (folder / f"{n:03}.request.json").read_bytes() == request
            record(tmp_path, n, request, plan_hash, 40 if arm == "collection" else 20)

    assert verify.EXPECTED["aime26"] != verify.EXPECTED["aime25"]
    assert audit.PLANS["aime26"] != audit.PLANS["aime25"]
    monkeypatch.setitem(verify.EXPECTED, "aime26", digest(compact(sequence)))
    monkeypatch.setitem(audit.PLANS, "aime26", plan_hash)
    return [*args, "--responses", str(tmp_path), "--json"]


def test_reconstruct_and_audit_followup(followup: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert verify.main([*followup[:4], "--json"]) == 0
    public = json.loads(capsys.readouterr().out)
    assert public["pairs"] == 30 and public["messages_sha256"] == verify.EXPECTED["aime26"]
    assert audit.main(followup) == 0
    text = capsys.readouterr().out
    assert "private" not in text and "example" not in text
    result = json.loads(text)
    assert result["requests"] == 60 and result["messages_sha256"] == public["messages_sha256"]
    assert result["readiness_cached_tokens"] == 3 and result["server_reset_verified"] is False
    assert result["paired_prompt_token_deltas"] == {"20": 30}
    assert result["after_other_condition"] == {"default": {"3": 24}, "collection": {"3": 24}}


@pytest.mark.parametrize("change", ["aime2026.jsonl", "aime25.yaml", "order", "history", "missing"])
def test_followup_rejects_drift(
    followup: list[str], tmp_path: Path, change: str, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "frozen"
    if change == "order":
        plan = json.loads((folder / "plan.json").read_bytes())
        plan["schedule"][:2] = plan["schedule"][1::-1]
        with pytest.raises(ValueError, match="Unexpected user request"):
            audit.messages("aime26", plan, tmp_path)
        return
    if change == "history":
        path = folder / "002.request.json"
        request = json.loads(path.read_bytes())
        request["messages"].insert(0, {"role": "assistant", "content": "private-history"})
        path.write_bytes(compact(request))
    elif change == "missing":
        (tmp_path / "060.response.json").unlink()
    else:
        asset = tmp_path / change
        asset.write_bytes(asset.read_bytes() + b"\n")
        assert verify.main([*followup[:4], "--json"]) == 1
        assert json.loads(capsys.readouterr().out) == {"ok": False}
    assert audit.main(followup) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
