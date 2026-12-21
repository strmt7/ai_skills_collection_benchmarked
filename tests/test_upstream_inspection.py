from __future__ import annotations

import subprocess

import inspect_upstream_sources as upstream

SOURCE = {"repo": "author/skills", "commit_sha": "a" * 40}


def test_release_policy_resolves_commit_rather_than_trusting_tag_target():
    requests = []

    def fetch(endpoint):
        requests.append(endpoint)
        if endpoint.endswith("releases/latest"):
            return {"draft": False, "prerelease": False, "tag_name": "release/2", "target_commitish": "main"}
        if "/commits/" in endpoint:
            return {"sha": "b" * 40}
        return {"full_name": "new-author/skills", "default_branch": "main", "license": {"spdx_id": "MIT"}}

    result = upstream.inspect_source(SOURCE, fetch)
    assert result["status"] == "update_available"
    assert result["canonical_repo"] == "new-author/skills"
    assert requests[-1].endswith("commits/refs%2Ftags%2Frelease%2F2")


def test_only_not_found_release_falls_back_to_default_branch():
    def fetch(endpoint):
        if endpoint.endswith("releases/latest"):
            raise RuntimeError("gh: Not Found (HTTP 404)")
        if "/commits/" in endpoint:
            return {"sha": "a" * 40}
        return {"full_name": "author/skills", "default_branch": "main", "license": None}

    result = upstream.inspect_source(SOURCE, fetch)
    assert result["status"] == "current"
    assert result["selected_ref"] == "main"
    assert result["license"] is None


def test_rate_limit_does_not_masquerade_as_no_release():
    def fetch(endpoint):
        if endpoint.endswith("releases/latest"):
            raise RuntimeError("rate limit (HTTP 403)")
        return {"full_name": "author/skills", "default_branch": "main"}

    result = upstream.inspect_source(SOURCE, fetch)
    assert result["status"] == "error"
    assert "403" in result["error"]
    assert "current_commit" not in result


def test_deferred_sources_never_enter_network_work_queue():
    sources = [SOURCE, {**SOURCE, "repo": "strmt7/project"}, {**SOURCE, "repo": "ZMB-UZH/omero-docker-extended"}]
    eligible, deferred = upstream.partition_sources(sources, include_owner=False)
    assert eligible == [SOURCE]
    assert len(deferred) == 2
    assert all(item["status"] == "deferred" for item in deferred)


def test_github_json_decoding_uses_utf8_on_windows(monkeypatch):
    def run(command, **kwargs):
        assert kwargs["encoding"] == "utf-8"
        return subprocess.CompletedProcess(command, 0, '{"description":"scientific 🧬 data"}', "")

    monkeypatch.setattr(upstream.subprocess, "run", run)
    assert upstream.github("repos/author/skills")["description"] == "scientific 🧬 data"


def test_retained_pin_uses_its_own_tag_and_rejects_retargeting():
    source = {**SOURCE, "selected_ref": "v1", "selection_policy": "retained packages from v1"}
    for sha in ("a" * 40, "b" * 40):
        calls: list[str] = []

        def fetch(endpoint, resolved=sha, requests=calls):
            requests.append(endpoint)
            if endpoint.endswith("/skills"):
                return {"full_name": "author/skills", "default_branch": "main"}
            return {"sha": resolved}

        result = upstream.inspect_source(source, fetch)
        assert calls == ["repos/author/skills", "repos/author/skills/commits/refs%2Ftags%2Fv1"]
        assert result["status"] == ("current" if sha == source["commit_sha"] else "error")
        assert result["pinned_ref"] == "v1"


def test_release_pin_never_falls_back_to_branch_on_missing_or_invalid_release():
    source = {**SOURCE, "selected_ref": "v1"}
    for response in (None, {}, {"tag_name": "v2", "draft": True}, {"tag_name": "v2", "prerelease": True}):

        def fetch(endpoint, release=response):
            if endpoint.endswith("/skills"):
                return {"full_name": "author/skills", "default_branch": "main"}
            assert endpoint.endswith("/releases/latest")
            if release is None:
                raise RuntimeError("gh: Not Found (HTTP 404)")
            return release

        result = upstream.inspect_source(source, fetch)
        assert result["status"] == "error"
        assert "current_commit" not in result


def test_snapshot_hashes_the_exact_lock_bytes(tmp_path):
    import hashlib
    import json

    lock = tmp_path / "lock.json"
    output = tmp_path / "result.json"
    raw = b'{"sources": []}\r\n'
    lock.write_bytes(raw)
    assert (
        upstream.main(["--lock", str(lock), "--output", str(output), "--observed-at-utc", "2026-12-18T00:00:00Z"]) == 0
    )
    assert json.loads(output.read_bytes())["source_lock_sha256"] == hashlib.sha256(raw).hexdigest()


def test_new_release_cannot_mask_a_moved_pin():
    def fetch(endpoint):
        if endpoint.endswith("/skills"):
            return {"full_name": "author/skills", "default_branch": "main"}
        if endpoint.endswith("/latest"):
            return {"tag_name": "v2", "draft": False, "prerelease": False}
        assert endpoint.endswith("refs%2Ftags%2Fv1")
        return {"sha": "b" * 40}

    result = upstream.inspect_source({**SOURCE, "selected_ref": "v1"}, fetch)
    assert result["status"] == "error"
    assert "Locked tag v1" in result["error"]
