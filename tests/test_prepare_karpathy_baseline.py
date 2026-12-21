"""The reference must be reproducible without installing any skill or running a model."""

import base64
import hashlib
import io
import json
import shutil
from pathlib import Path

import prepare_karpathy_baseline as baseline
import pytest

SAMPLE = b"frozen instructions\n"


class Response(io.BytesIO):
    status = 200
    url = baseline.URL


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    folder = Path("benchmarks/agent-effectiveness/development")
    (tmp_path / folder).mkdir(parents=True)
    for version in (1, 2):
        path = folder / f"protocol-v{version}.json"
        shutil.copyfile(baseline.ROOT / path, tmp_path / path)
    baseline.check_protocols(tmp_path)
    monkeypatch.setattr(baseline, "ROOT", tmp_path)

    def unexpected(*args, **kwargs):
        pytest.fail("Unexpected network access")

    monkeypatch.setattr(baseline, "urlopen", unexpected)
    return tmp_path / baseline.TARGET


def response(**overrides):
    metadata = dict(
        path=baseline.SOURCE,
        type="file",
        html_url=baseline.PAGE,
        encoding="base64",
        size=len(SAMPLE),
        content=base64.encodebytes(SAMPLE).decode(),
    )
    return Response(json.dumps({**metadata, **overrides}).encode())


def sample_pin(monkeypatch):
    monkeypatch.setattr(baseline, "DIGEST", hashlib.sha256(SAMPLE).hexdigest())
    monkeypatch.setattr(baseline, "SIZE", len(SAMPLE))
    for file in (baseline.ROOT / "benchmarks/agent-effectiveness/development").glob("protocol-v*.json"):
        data = json.loads(file.read_bytes())
        data["conditions"]["karpathy"]["skills"][0]["sha256"] = baseline.DIGEST
        file.write_bytes(json.dumps(data).encode())


def test_cold_then_warm_and_offline(checkout, monkeypatch, capsys):
    assert baseline.main(["--check", "--json"]) == 1
    assert not json.loads(capsys.readouterr().out)["ok"]
    assert not checkout.parent.exists()
    sample_pin(monkeypatch)
    calls = []

    def request(url, timeout):
        calls.append((url, timeout))
        return response()

    monkeypatch.setattr(baseline, "urlopen", request)
    for args, acquired in [([], True), ([], False), (["--check"], False)]:
        assert baseline.main([*args, "--json"]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["ok"] and result["acquired"] is acquired
        assert result["sha256"] == hashlib.sha256(checkout.read_bytes()).hexdigest()
    assert calls == [(baseline.URL, 15)]
    assert list(checkout.parent.iterdir()) == [checkout]


@pytest.mark.parametrize("version,arm", [(1, "default"), (2, "karpathy")])
def test_protocol_drift_precedes_download(checkout, version, arm):
    path = baseline.ROOT / f"benchmarks/agent-effectiveness/development/protocol-v{version}.json"
    record = json.loads(path.read_bytes())
    record["conditions"][arm]["skills"] = [{"sha256": baseline.DIGEST}]
    path.write_bytes(json.dumps(record).encode())
    with pytest.raises(ValueError, match="comparison inputs"):
        baseline.prepare(baseline.ROOT, check=False)
    assert not checkout.exists()


@pytest.mark.parametrize(
    "invalid",
    [
        {"content": base64.b64encode(SAMPLE.upper()).decode()},
        {"content": "!"},
        {"path": "README.md"},
        {"size": 0},
        {"html_url": baseline.PAGE.replace(baseline.REVISION, "main")},
        {"type": "dir"},
    ],
)
def test_wrong_download_never_published(checkout, monkeypatch, invalid):
    sample_pin(monkeypatch)
    monkeypatch.setattr(baseline, "urlopen", lambda *a, **kw: response(**invalid))
    assert baseline.main([]) == 1
    assert not checkout.exists()


def test_preserve_existing_invalid_input(checkout):
    checkout.parent.mkdir(parents=True)
    checkout.write_bytes(b"existing")
    assert baseline.main([]) == 1
    assert checkout.read_bytes() == b"existing"


def test_concurrent_writer_cannot_be_overwritten(checkout, monkeypatch):
    sample_pin(monkeypatch)

    def competing_download():
        checkout.parent.mkdir(parents=True)
        checkout.write_bytes(b"someone else's file")
        return SAMPLE

    monkeypatch.setattr(baseline, "download", competing_download)
    assert baseline.main([]) == 1
    assert checkout.read_bytes() == b"someone else's file"
    assert list(checkout.parent.iterdir()) == [checkout]


@pytest.mark.parametrize("case", ["oversized", "duplicate", "redirect", "status", "truncated"])
def test_invalid_api_response_leaves_no_input(checkout, monkeypatch, case):
    reply = response()
    if case == "oversized":
        reply = Response(b" " * 16385)
    elif case == "duplicate":
        reply = Response(b'{"path":"x","path":"y"}')
    elif case == "redirect":
        reply.url += "?moved"
    elif case == "status":
        reply.status = 404
    else:
        reply = Response(b'{"content":')
    monkeypatch.setattr(baseline, "urlopen", lambda *a, **kw: reply)
    assert baseline.main(["--json"]) == 1
    assert not checkout.parent.exists()
