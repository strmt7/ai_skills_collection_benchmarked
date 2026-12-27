"""Independent editor, opt-in and cross-condition controls. No model or container."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import _muse_installed as skills
import _muse_pair as paired
import audit_muse_installed as cohort
import muse_installed as study
import pytest

TREE = {"src/Run.php": "call();\n", "src/Support.php": "function existing() {}\n"}
EDIT = b"src/Run.php\n<<<<<<< SEARCH\ncall();\n=======\n$obj->existing();\nFoo::absent();\n>>>>>>> REPLACE\n"
GUIDE = skills.Guide("helper", "menu-only-marker", "entrypoint-marker", "procedure-marker")
MENU = {GUIDE.name: GUIDE}
ASK = b"GUIDE helper\nFIND call"


@pytest.mark.parametrize(
    ("reply", "outcome"),
    [
        (b"", "omitted"),
        (b"GUIDE helper", "delivered"),
        (b"GUIDE helper\nGUIDE helper", "invalid"),
        (b"GUIDE", "invalid"),
        (b"GUIDE ../elsewhere", "invalid"),
        (b"guide helper", "omitted"),
        (b"GUIDE helper extra", "invalid"),
    ],
)
def test_explicit_choice_or_nothing(reply: bytes, outcome: str) -> None:
    queries = b"\n".join([b"FIND call"] * 6)
    pick, state, lookup = skills.selection("collection", MENU, reply + b"\n" + queries)
    assert state == outcome and (pick == GUIDE) == (outcome == "delivered")
    assert lookup.endswith(queries)
    assert skills.selection("default", MENU, reply)[:2] == (None, "unavailable")
    with pytest.raises(ValueError):
        skills.selection("collection", MENU, b"x" * 65537)


def test_post_run_diagnosis_keeps_the_frozen_edit_decision() -> None:
    shown = {"src/Run.php": ["call();\n"]}
    files = {**TREE, "src/Run.php": "first();\ncall();\n"}
    assert cohort.edit_status(EDIT, files, shown) == "applicable"
    assert cohort.edit_status(b"invalid", files, shown) == "format"
    assert cohort.edit_status(EDIT.replace(b"Run.php", b"Missing.php"), files, shown) == "absent_path"
    assert cohort.edit_status(EDIT.replace(b"call();\n", b""), files, shown) == "empty_search"
    same = EDIT.replace(b"$obj->existing();\nFoo::absent();", b"call();")
    assert cohort.edit_status(same, files, shown) == "identical_replacement"
    hidden = EDIT.replace(b"call();", b"first();")
    wrong = EDIT.replace(b"call();", b"  call();")
    assert cohort.edit_status(hidden, files, shown) == "outside_excerpt"
    assert cohort.edit_status(wrong, files, shown) == "absent_source_text"
    assert cohort.edit_status(EDIT + wrong + same, files, shown) == "absent_source_text"
    for draft in (hidden, wrong, same):
        assert skills.draft_check(draft, files, shown)[1]["reason"] == "unseen_or_unchanged"


def test_same_source_access_and_feedback() -> None:
    trial = skills.Repair("call", TREE, MENU, {})
    base = trial.preview("default")
    assert GUIDE.description not in base and GUIDE.description in trial.preview("collection")
    assert GUIDE.body not in trial.preview("collection")
    for steps in [[ASK], [ASK, EDIT]]:
        default = trial.request("default", steps)
        assert default == trial.request("collection", [b"FIND call", *steps[1:]])
        assert default == trial.request("collection", [b"GUIDE missing\nFIND call", *steps[1:]])
        assert default == trial.request("default", [b"FIND call", *steps[1:]])
        body = json.loads(default)["messages"][0]["content"]
        message = json.loads(trial.request("collection", steps))["messages"]
        assert message == [{"role": "user", "content": GUIDE.delivery() + body}]
    assert "src/Support.php:1" in body and "absent — no matching declaration" in body
    for arm in paired.ARMS:
        kept, shown, info = trial.submission(arm, [ASK, EDIT, b" KEEP\n"])
        assert kept == EDIT and info["kept"] and set(shown) == {"src/Run.php"}
        assert info["draft"] == {"applicable": True, "searched": 2, "unmatched": 1}
        assert info["delivered"] == (GUIDE.record() if arm == "collection" else None)
        assert trial.submission(arm, [ASK, EDIT, b""])[0] == b""
        assert trial.submission(arm, [ASK, EDIT, b"KEEP extra"])[0] == b"KEEP extra"
        assert trial.submission(arm, [ASK, b"bad", EDIT])[0] == EDIT


def test_rejected_drafts_remain_visible_without_hidden_context() -> None:
    trial = skills.Repair("call", TREE, MENU, {})
    for draft, reason in [
        (b"", "empty"),
        (b"unknown", "format"),
        (EDIT.replace(b"call();", b"unseen();"), "unseen_or_unchanged"),
    ]:
        raw = trial.request("default", [ASK, draft])
        assert f"({reason})".encode() in raw and b"function existing" not in raw
        assert trial.submission("default", [ASK, draft, b"KEEP"])[0] == draft
    assert b"over budget" in trial.request("default", [ASK, b"x" * 65537])
    extra = EDIT.replace(b"$obj->existing();", b"".join(f"$a->n{i}();".encode() for i in range(20)))
    assert skills.draft_check(extra, TREE, {"src/Run.php": ["call();\n"]})[1]["searched"] == skills.MAX_SYMBOLS


@pytest.fixture(params=paired.ARMS)
def replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> study.Study:
    monkeypatch.setattr(paired, "MODEL_SHA256", paired.sha256(b"example"))
    monkeypatch.setattr(study.repair, "project_issue", lambda *_: "call")
    monkeypatch.setattr(study, "sources", lambda *_: TREE)
    case = {
        "inputs": {"base_commit": "base"},
        "observed": {"holds": []},
        "issue_sha256": "issue",
        "source_sha256": "archive",
        "source_count": 2,
    }
    item = study.build("id", case, request.param, MENU, "manifest", tmp_path, tmp_path, "example")
    item.save(tmp_path / "paired")
    return item


def respond(root: Path, item: study.Study, i: int, reply: str) -> None:
    control = {**item.plan["options"], "messages": [{"role": "user", "content": "Reply with the single word READY."}]}
    body = (
        (root / f"paired/{i:03}.request.json").read_bytes()
        if i
        else json.dumps(control, separators=(",", ":")).encode()
    )
    attempt = {
        "run_id": "trial",
        "position": i,
        "profile_revision": "fixed",
        "plan_sha256": paired.sha256(paired.encode(item.plan)),
        "request_sha256": paired.sha256(body),
        "start": f"2026-01-02T00:00:0{i}+00:00",
    }
    response = {
        "id": f"r{i}",
        "model": "example",
        "choices": [{"message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}],
        "timings": {"cache_n": 1, "prompt_n": 2, "predicted_n": 4},
        "usage": {
            "prompt_tokens": 3,
            "completion_tokens": 4,
            "total_tokens": 7,
            "prompt_tokens_details": {"cached_tokens": 1},
        },
    }
    meta = {
        **attempt,
        "end": f"2026-01-02T00:00:0{i}.1+00:00",
        "elapsed_ms": 100,
        "resolved": "example",
        "response_sha256": paired.sha256(paired.encode(response)),
    }
    for kind, data in [("attempt", attempt), ("meta", meta), ("response", response)]:
        (root / f"{i:03}.{kind}.json").write_bytes(paired.encode(data))


def test_serial_requests_rebuild_from_own_prefix(tmp_path: Path, replay: study.Study) -> None:
    respond(tmp_path, replay, 0, "READY")
    for i, slot in enumerate(replay.plan["schedule"], 1):
        guided = slot["condition"] == "collection"
        if slot["stage"] == "navigate":
            digest = slot["request_sha256"]
            reply = ASK.decode()
        else:
            digest = replay.advance(tmp_path, i)["request_sha256"]
            with pytest.raises(FileExistsError):
                replay.advance(tmp_path, i)
            reply = ("alpha" if guided else "beta") if slot["stage"] == "draft" else "KEEP"
        body = paired.pinned(tmp_path / f"paired/{i:03}.request.json", digest)
        assert len(json.loads(body)["messages"]) == 1
        assert (GUIDE.body.encode() in body) == (guided and slot["stage"] != "navigate")
        assert (b"alpha" in body) == (guided and slot["stage"] == "review")
        assert (b"beta" in body) == (not guided and slot["stage"] == "review")
        respond(tmp_path, replay, i, reply)
    answers, audit = study.repair.serial(tmp_path / "paired", tmp_path, replay.plan, 6, replay.body)
    assert len(answers) == len(audit["usage"]) == 6 and not audit["server_reset_verified"]
    (tmp_path / "paired/002.request.json").write_bytes((tmp_path / "paired/005.request.json").read_bytes())
    with pytest.raises(ValueError, match="Unbound"):
        study.repair.serial(tmp_path / "paired", tmp_path, replay.plan, 6, replay.body)


@pytest.mark.parametrize("failure", ["manual", "missing_link", "tamper", "manifest", "inline", "library", "identity"])
def test_verify_delivery_route(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str) -> None:
    entry = ".agents/skills/helper/SKILL.md"
    guide = "docs/revised/SKILL.md"
    wrapper = f"---\nname: helper\ndescription: read\nmetadata:\n  source_skill_id: current\n---\n[maintained instructions](../../../{guide})"

    def prepare(header: str) -> str:
        files = {}
        for path, raw in ((entry, header.encode()), (guide, b"procedure")):
            (tmp_path / path).parent.mkdir(exist_ok=True, parents=True)
            (tmp_path / path).write_bytes(raw)
            files[path] = {"sha256": paired.sha256(raw)}
        manifest = paired.encode(
            {
                "collection_commit": "fixed",
                "files": files,
                "skills": [{"id": "current", "entrypoint": entry, "maintained_entrypoint": guide}],
            }
        )
        (tmp_path / "package-manifest.json").write_bytes(manifest)
        return paired.sha256(manifest)

    info: dict[str, Any] = {"collection_commit": "fixed", "variant": "maintained"}

    def verify(path: Path, *, installed: Path, rebuild_from: Path) -> dict[str, Any]:
        assert installed == tmp_path and rebuild_from == tmp_path and path == tmp_path / "package.zip"
        return info

    monkeypatch.setattr(skills.package_skills, "verify", verify)

    def read(digest: str) -> skills.Guide:
        return skills.guides(tmp_path / "package.zip", tmp_path, tmp_path, digest)["helper"]

    digest = prepare(wrapper)
    assert read(digest) == skills.Guide("helper", "read", wrapper, "procedure")
    if failure == "manual":
        digest = prepare(wrapper.replace("name:", "disable-model-invocation: true\nname:"))
    elif failure == "missing_link":
        digest = prepare(wrapper.replace(guide, "other"))
    elif failure == "identity":
        digest = prepare(wrapper.replace("current", "other"))
    elif failure == "tamper":
        (tmp_path / guide).write_bytes(b"changed")
    elif failure == "manifest":
        digest = "0" * 64
    else:
        info[failure] = True
    with pytest.raises(ValueError):
        read(digest)


def test_replay_preserves_exposed_population() -> None:
    protocol, assignments, cases = study.cohort(paired.sha256(study.PROTOCOL.read_bytes()))
    assert len(cases) == 10 and len(protocol["plans"]) == 4
    assert list(protocol["plans"]) == [key for key, slot in assignments.items() if slot]
    assert all(not cases[key]["observed"]["holds"] for key in protocol["plans"])


@pytest.mark.parametrize("reply", ["GUIDE helper", "GUIDE unavailable", ""])
def test_verify_all_prefix_receipts(tmp_path: Path, replay: study.Study, reply: str) -> None:
    respond(tmp_path, replay, 0, "READY")
    digest = paired.sha256(paired.encode(replay.plan))
    for pos, slot in enumerate(replay.plan["schedule"], 1):
        if slot["stage"] != "navigate":
            receipt = {
                "ok": True,
                "task": replay.plan["task"],
                "scope": replay.plan["scope"],
                "plan_sha256": digest,
                **replay.advance(tmp_path, pos),
            }
            (tmp_path / f"{pos:03}.receipt").write_bytes(paired.encode(receipt))
        respond(tmp_path, replay, pos, reply if slot["stage"] == "navigate" else "draft")
    verified = cohort.audit_issue(tmp_path, replay, digest)
    observed = cohort.verify_sequence([(tmp_path, 6, verified["records_sha256"])])
    assert observed == {"issues": 1, "responses": 7, "profile_revisions": 1, "server_reset_verified": False}
    failed = tmp_path / "003.receipt"
    record = paired.read_metadata(failed)
    failed.write_bytes(paired.encode({**record, "prefix_sha256": "a" * 64}))
    with pytest.raises(ValueError, match="prefix"):
        cohort.audit_issue(tmp_path, replay, digest)


@pytest.mark.parametrize(
    "change", ["identity", "metadata", "profile", "reuse", "overlap", "digest", "sequence", "valid"]
)
def test_verify_across_issue_boundaries(tmp_path: Path, change: str) -> None:
    runs = []
    for j in range(2):
        folder = tmp_path / str(j)
        folder.mkdir()
        entries = []
        for i in range(2):
            stamp = j * 2 + i
            when = 1 if change == "overlap" and stamp == 2 else stamp
            rid = 0 if change == "identity" and stamp == 3 else stamp
            raw = paired.encode({"id": str(rid), "position": stamp})
            meta = {
                "position": i,
                "start": f"2026-02-01T10:00:0{when}Z",
                "end": f"2026-02-01T10:00:0{when}.1Z",
                "profile_revision": str(j) if change == "profile" else "fixed",
                "run_id": "duplicate" if change == "reuse" else str(j),
                "response_sha256": paired.sha256(raw),
            }
            entries.append(meta)
            if change == "digest" and stamp == 2:
                raw += b"\n"
            (folder / f"{i:03}.response.json").write_bytes(raw)
            (folder / f"{i:03}.meta.json").write_bytes(paired.encode(meta))
        digest = paired.sha256(paired.encode(entries))
        runs.append((folder, 1, "f" * 64 if change == "metadata" else digest))
    if change == "valid":
        assert cohort.verify_sequence(runs)["responses"] == 4
    else:
        with pytest.raises(ValueError):
            cohort.verify_sequence(runs[::-1] if change == "sequence" else runs)
