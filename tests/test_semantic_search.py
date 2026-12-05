"""Reject stale or forged retrieval evidence and retain literal query scopes."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import prepare_semantic_corpus as corpus
import pytest
import search_semantic_corpus as search
import yaml


@pytest.mark.skipif(sys.platform != "linux", reason="Linux Unix socket addressing")
def test_relative_linux_runtime_requires_owned_corpus_directory(tmp_path: Path) -> None:
    base = tmp_path / ("portable corpus " * 12)
    base.mkdir()
    runtime = base / "runtime-0123456789ab"
    runtime.mkdir()
    assert len(os.fsencode(runtime / "daemon.sock")) > 108
    assert search.relative_linux_runtime(base, runtime.name) == "../runtime-0123456789ab"
    for rejected in ("../runtime-0123456789ab", "/tmp/runtime-0123456789ab", "runtime-012345678900"):
        with pytest.raises(ValueError, match="private Linux runtime directory"):
            search.relative_linux_runtime(base, rejected)
    alias = base / "runtime-abcdefabcdef"
    alias.symlink_to(runtime, target_is_directory=True)
    with pytest.raises(ValueError, match="linked publication path"):
        search.relative_linux_runtime(base, alias.name)


@pytest.fixture
def bound(tmp_path: Path) -> tuple[Path, Path, dict, dict]:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "--quiet", str(root)], check=True)
    (root / ".gitignore").write_text(".venv/\n", encoding="utf-8")
    (root / "skills").mkdir()
    (root / "skills/source.md").write_bytes(b"first\r\nprecise evidence\r\nlast\r\n")
    base = root / ".venv/index"
    corpus.prepare(root, base, ["skills"], check=False)
    manifest = json.loads((base / "manifest.json").read_bytes())
    response = {
        "success": True,
        "results": [
            {
                "file_path": "skills/source.md",
                "start_line": 2,
                "end_line": 2,
                "content": "precise evidence",
                "score": 0.5,
            }
        ],
        "total_returned": 1,
        "offset": 0,
    }
    return root, base, manifest, response


def test_exact_source_and_one_based_coordinates(bound):
    _, base, manifest, response = bound
    assert search.verify_response(response, base, manifest, ["skills/**"], 3)[0]["source_span_verified"]
    response["results"][0].update(start_line=1, end_line=3, content="first\r\nprecise evidence\r\nlast")
    assert search.verify_response(response, base, manifest, [], 3)


def test_repeated_spans_share_source_bytes_only_within_one_response(bound, monkeypatch):
    _, base, manifest, response = bound
    response["results"].append({**response["results"][0], "start_line": 3, "end_line": 3, "content": "last"})
    response["total_returned"] = 2
    reads = []
    read_file = corpus.regular_file

    def record(path, name):
        reads.append(name)
        return read_file(path, name)

    monkeypatch.setattr(corpus, "regular_file", record)
    checks = search.verify_response(response, base, manifest, [], 3)
    assert len(checks) == 2
    assert reads == ["skills/source.md"]

    response["results"][1]["content"] = "missing from line three"
    with pytest.raises(ValueError, match="differs from its source span"):
        search.verify_response(response, base, manifest, [], 3)
    assert reads == ["skills/source.md"] * 2

    (base / "tree/skills/source.md").write_bytes(b"changed between queries")
    with pytest.raises(ValueError, match="source binding"):
        search.verify_response(response, base, manifest, [], 3)
    assert reads == ["skills/source.md"] * 3


def test_unicode_separator_stays_inside_the_provider_line_span(bound):
    root, base, _, response = bound
    text = "precise\u2028evidence"
    (root / "skills/source.md").write_bytes(f"first\r\n{text}\r\nlast\r\n".encode())
    revised = base.with_name("unicode-index")
    corpus.prepare(root, revised, ["skills"], check=False)
    manifest = json.loads((revised / "manifest.json").read_bytes())
    hit = response["results"][0]
    hit["content"] = text
    assert search.verify_response(response, revised, manifest, [], 3)
    hit.update(start_line=3, end_line=3, content="last")
    assert search.verify_response(response, revised, manifest, [], 3)


@pytest.mark.parametrize(
    "change",
    [
        "empty",
        "boolean_count",
        "boolean_offset",
        "nonobject_hit",
        "nonstring_content",
        "count",
        "offset",
        "scope",
        "outside",
        "content",
        "line",
        "boolean_line",
        "nonfinite",
        "boolean_score",
        "excluded",
    ],
)
def test_forged_or_empty_hits_are_rejected(bound, change):
    _, base, manifest, original = bound
    response = copy.deepcopy(original)
    hit = response["results"][0]
    paths = []
    if change == "empty":
        response.update(results=[], total_returned=0)
    elif change == "boolean_count":
        response["total_returned"] = True
    elif change == "boolean_offset":
        response["offset"] = False
    elif change == "nonobject_hit":
        response["results"] = [None]
    elif change == "nonstring_content":
        hit["content"] = None
    elif change == "count":
        response["total_returned"] = 2
    elif change == "offset":
        response["offset"] = 1
    elif change == "scope":
        paths = ["tools/**"]
    elif change == "outside":
        hit["file_path"] = "../outside.md"
    elif change == "content":
        hit["content"] = "invented evidence"
    elif change == "line":
        hit["start_line"] = 0
    elif change == "boolean_line":
        hit["start_line"] = True
    elif change == "nonfinite":
        hit["score"] = float("nan")
    elif change == "boolean_score":
        hit["score"] = True
    else:
        manifest["files"]["skills/source.md"]["excluded_reason"] = "contains_nul"
    with pytest.raises(ValueError):
        search.verify_response(response, base, manifest, paths, 3)


def test_changed_retrieved_bytes_fail_binding(bound):
    _, base, manifest, response = bound
    (base / "tree/skills/source.md").write_text("different", encoding="utf-8")
    with pytest.raises(ValueError, match="source binding"):
        search.verify_response(response, base, manifest, [], 3)


@pytest.mark.parametrize("supervised", [False, True])
def test_external_provider_root_preserves_project_source_binding(bound, tmp_path, monkeypatch, capsys, supervised):
    root, base, _, response = bound
    provider_root = tmp_path / "collection"
    providers = provider_root / ".venv/providers"
    providers.mkdir(parents=True)
    python = provider_root / ".venv/python.exe"
    python.write_bytes(b"not executed")
    proof = provider_root / "proof.json"
    proof.write_text("{}", encoding="utf-8")
    observed = []

    def environment(*args):
        observed.append(args)
        return {}

    monkeypatch.setattr(search, "local_environment", environment)
    real_run = subprocess.run

    def run(command, **kwargs):
        if command[0] != str(python):
            return real_run(command, **kwargs)
        assert kwargs["cwd"] == base / "tree"
        assert kwargs["env"].get("COCOINDEX_CODE_DAEMON_SUPERVISED") == ("1" if supervised else None)
        assert json.loads(kwargs["input"])["project_root"] == str(base / "tree")
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps({"response": response, "project_status": {"indexing": False, "index_exists": True}}),
            stderr="",
        )

    monkeypatch.setattr(search.subprocess, "run", run)
    assert (
        search.main(
            [
                "--root",
                str(root),
                "--provider-root",
                str(provider_root),
                "--corpus",
                str(base),
                "--python",
                str(python),
                "--provider-dir",
                str(providers),
                "--model-proof",
                str(proof),
                "--query",
                "precise evidence",
                "--json",
                *(["--supervised-daemon"] if supervised else []),
            ]
        )
        == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result["source_root"] == str(root)
    assert result["provider_root"] == str(provider_root)
    assert observed[0][0] == provider_root
    assert result["source_checks"][0]["source_span_verified"]


def test_indexed_source_cannot_shadow_a_provider_import(bound, monkeypatch, capsys):
    root, _, _, response = bound
    (root / "probe_index_import.py").write_text(
        "from pathlib import Path\nPath('indexed-source-executed.txt').write_text('fixture executed')\nORIGIN='source'\n",
        encoding="utf-8",
    )
    base = root / ".venv/import-boundary"
    assert corpus.prepare(root, base, ["skills", "probe_index_import.py"], check=False)["ok"]
    providers = root / ".venv/providers"
    providers.mkdir()
    (providers / "probe_index_import.py").write_text("ORIGIN='provider'\n", encoding="utf-8")
    (root / "unused-proof.json").write_text("{}", encoding="utf-8")
    env = {key: value for key, value in os.environ.items() if key.upper() in {"SYSTEMROOT", "WINDIR", "PATH"}}
    env.update(PYTHONPATH=str(providers), PYTHONNOUSERSITE="1", PYTHONUTF8="1")
    monkeypatch.setattr(search, "local_environment", lambda *args: env)
    report = {"response": response, "project_status": {"indexing": False, "index_exists": True}}
    worker = (
        "import json,probe_index_import\n"
        f"report=json.loads({json.dumps(report)!r})\n"
        "report['import_origin']=probe_index_import.ORIGIN\nprint(json.dumps(report))\n"
    )
    monkeypatch.setattr(search, "CLIENT", worker)
    status = search.main(
        [
            "--root",
            str(root),
            "--corpus",
            str(base),
            "--python",
            sys.executable,
            "--provider-dir",
            str(providers),
            "--model-proof",
            str(root / "unused-proof.json"),
            "--query",
            "fixture import boundary",
            "--json",
        ]
    )
    assert status == 0
    assert json.loads(capsys.readouterr().out)["import_origin"] == "provider"
    assert not (base / "tree/indexed-source-executed.txt").exists()


def test_stale_source_rejects_before_provider_call(bound, monkeypatch, capsys):
    root, base, _, _ = bound
    (root / "skills/source.md").write_text("new source", encoding="utf-8")
    monkeypatch.setattr(search, "local_environment", lambda *args: pytest.fail("stale input reached provider"))
    assert (
        search.main(
            [
                "--root",
                str(root),
                "--corpus",
                str(base),
                "--python",
                "missing",
                "--provider-dir",
                "missing",
                "--model-proof",
                "missing",
                "--query",
                "evidence",
                "--json",
            ]
        )
        == 1
    )
    assert "stale corpus" in json.loads(capsys.readouterr().out)["errors"][0]


@pytest.mark.parametrize("hash_format", ["mapping", "records"])
def test_environment_clears_host_mapping_and_rejects_model_drift(bound, monkeypatch, hash_format):
    root, base, _, _ = bound
    python = root / ".venv/python.exe"
    python.write_bytes(b"test executable path, not executed")
    providers = root / ".venv/providers"
    providers.mkdir()
    model = root / ".venv/model"
    model.mkdir()
    (model / "model.safetensors").write_bytes(b"fixed fixture bytes")
    proof = root / "proof.json"
    expected = {"model.safetensors": hashlib.sha256(b"fixed fixture bytes").hexdigest()}
    proof.write_text(
        json.dumps(
            {
                "custom_code_present": False,
                "files": expected
                if hash_format == "mapping"
                else [{"path": name, "sha256": digest} for name, digest in expected.items()],
            }
        )
    )
    (base / "config").mkdir()
    settings = {"embedding": {"provider": "sentence-transformers", "device": "cpu", "model": str(model)}}
    (base / "config/global_settings.yml").write_text(yaml.safe_dump(settings))
    monkeypatch.setenv("COCOINDEX_CODE_HOST_CWD", "unrelated-project")
    monkeypatch.setenv("COCOINDEX_CODE_DB_PATH_MAPPING", "unrelated-index")
    monkeypatch.setenv("PYTHONHOME", str(root / "foreign-runtime"))
    env = search.local_environment(root, base, python, providers, proof)
    assert "COCOINDEX_CODE_HOST_CWD" not in env and "COCOINDEX_CODE_DB_PATH_MAPPING" not in env
    assert env["HF_HUB_OFFLINE"] == env["TRANSFORMERS_OFFLINE"] == "1"
    assert "PYTHONHOME" not in env and env["PYTHONSAFEPATH"] == env["PYTHONNOUSERSITE"] == "1"
    child = subprocess.run(
        [sys.executable, "-c", "import sys; print(int(sys.dont_write_bytecode))"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    assert child.stdout.strip() == "1"
    (model / "model.safetensors").write_bytes(b"changed")
    with pytest.raises(ValueError, match="pinned proof"):
        search.local_environment(root, base, python, providers, proof)


@pytest.mark.parametrize("change_during_query", [False, True])
def test_literal_request_transport_and_source_change_during_query(bound, monkeypatch, capsys, change_during_query):
    root, base, _, response = bound
    python = root / ".venv/python.exe"
    python.write_bytes(b"not executed")
    providers = root / ".venv/providers"
    providers.mkdir()
    proof = root / "proof.json"
    proof.write_text("{}")
    real_run = subprocess.run

    def provider_run(command, **kwargs):
        if command[0] != str(python):
            return real_run(command, check=kwargs.pop("check", False), **kwargs)
        request = json.loads(kwargs["input"])
        assert request["paths"] == ["skills/**"]
        assert request["query"] == "$UNCHANGED precise evidence"
        if change_during_query:
            (root / "skills/source.md").write_text("changed while querying")
        report = {"response": response, "project_status": {"indexing": False, "index_exists": True}}
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps(report), stderr="")

    monkeypatch.setattr(search.subprocess, "run", provider_run)
    monkeypatch.setattr(search, "local_environment", lambda *args: {})
    code = search.main(
        [
            "--root",
            str(root),
            "--corpus",
            str(base),
            "--python",
            str(python),
            "--provider-dir",
            str(providers),
            "--model-proof",
            str(proof),
            "--query",
            "$UNCHANGED precise evidence",
            "--path",
            "skills/**",
            "--json",
        ]
    )
    assert code == int(change_during_query)
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is (not change_during_query)
    if change_during_query:
        assert "source binding changed" in report["errors"][0]
