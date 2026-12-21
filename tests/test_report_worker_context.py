"""Exercise the cross-layout checks separately from the worker replay verifier."""

import hashlib
import json
from contextlib import contextmanager
from uuid import uuid4

import pytest
import report_worker_context as context

from tests.native_request import message


def transcript(
    folder, phases, installation, listing, *, drift=False, project="文", settings_drift=False, activation=None
):
    client = folder / "client"
    client.mkdir(parents=True)
    records = []
    for phase in phases:
        payload = message("")
        if settings_drift and phase == "visible":
            payload["instructions"] = "other instructions"
        meta = payload["client_metadata"]
        meta["x-codex-installation-id"] = installation
        turn = json.loads(meta["x-codex-turn-metadata"])
        turn["installation_id"] = installation
        meta["x-codex-turn-metadata"] = json.dumps(turn)
        extra = {"visible": listing, "documented": listing + project, "restored": "!" if drift else ""}
        payload["input"] = [
            {"id": str(uuid4()), "type": "additional_tools", "tools": []},
            {
                "type": "message",
                "id": str(uuid4()),
                "role": "user",
                "content": [{"text": "private prompt"}, {"text": extra.get(phase, "")}],
            },
        ]
        if phase == "active":
            payload["input"].append(
                {"id": str(uuid4()), "type": "message", "role": "user", "content": [{"text": activation or listing}]}
            )
        records.append(json.dumps(dict(phase=phase, raw=json.dumps(payload))))
    raw = "\n".join(records).encode()
    (client / "01-requests.stdout.native").write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def pair(tmp_path, monkeypatch, change="", guide="😀"):
    reports = {}
    installation = str(uuid4())
    layouts = [("direct", "😀"), ("library", "λ")]
    if change.startswith("triple"):
        layouts.append(("inline", "😀"))
    for name, listing in layouts:
        path = tmp_path / name
        library = name == "library"
        fresh_id = installation if change == "installation" else str(uuid4())
        clean = transcript(path / "clean", context.controls.PHASES[:3], fresh_id, "")
        project = "文文" if library and change == "larger-project" else "文"
        if name == "inline" and change == "triple-drift":
            project = "字"
        staged = transcript(
            path,
            context.controls.PHASES,
            str(uuid4()),
            listing,
            drift=library and change == "neutral",
            project=project,
            activation="guide 😀" if name == "inline" and change != "triple-identical" else None,
            settings_drift=library and change == "settings",
        )
        reports[path] = dict(
            image_id="image",
            resources={"cpu": 2 if library and change == "resources" else 1},
            client_sha256="client",
            worker_sha256="worker",
            controller_sha256="controller",
            container_sha256="direct" if name == "inline" and change == "triple-reuse" else name,
            requests_sha256=staged,
            package_free=dict(
                container_sha256="same" if change == "container" else name + "-clean", requests_sha256=clean
            ),
            package=dict(manifest_sha256="manifest"),
            request_control=dict(
                neutral_request=dict(listed=4, listing_bytes=len(listing.encode()) + int(change == "listing"))
            ),
        )

    @contextmanager
    def replay(source, folder, target):
        assert source == context.discovery.TreePreview(
            "tree",
            ("id",),
            folder.name == "library",
            folder.name == "inline" or (change == "inline" and folder.name == "direct"),
        )
        assert target == ("skill-library" if source.library else "example")
        path = folder / "included/improved/skills/example/SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"other" if change == "guide" and source.library else guide.encode())
        yield reports[folder], folder

    monkeypatch.setattr(context.discovery, "replay_layout", replay)
    return [
        "--tree",
        "tree",
        "--skill",
        "id",
        "--request-skill",
        "example",
        "--direct",
        str(tmp_path / "direct"),
        "--library",
        str(tmp_path / "library"),
        "--json",
    ]


def test_measures_message_bytes_without_disclosing_text(tmp_path, monkeypatch, capsys):
    assert context.main(pair(tmp_path, monkeypatch)) == 0
    raw = capsys.readouterr().out
    assert "private prompt" not in raw
    report = json.loads(raw)
    assert report["neutral_bytes_saved_by_library"] == 2
    assert report["bytes_saved_with_project_by_library"] == 2
    assert report["layouts"]["direct"]["listing_with_project_bytes"] == 7
    assert report["layouts"]["library"]["explicit_activation_bytes"] == 2
    assert report["maintained_guide"] == {
        "direct_inline_body_verified": False,
        "path": "included/improved/skills/example/SKILL.md",
        "sha256": hashlib.sha256("😀".encode()).hexdigest(),
        "bytes": 4,
        "verbatim_in_activation": {"direct": True, "library": False},
    }


@pytest.mark.parametrize("body,expected", [("😀", 0), ("private prompt", 1)])
def test_inline_guide_must_appear_in_the_activation(tmp_path, monkeypatch, capsys, body, expected):
    args = pair(tmp_path, monkeypatch, "inline", guide="---\nname: example\n---\n" + body)
    assert context.main([*args, "--inline"]) == expected
    result = json.loads(capsys.readouterr().out)
    if not expected:
        assert result["maintained_guide"]["direct_inline_body_verified"] is True
        assert result["maintained_guide"]["verbatim_in_activation"]["direct"] is False
    else:
        assert "omitted" in result["error"]


def test_guide_in_prior_messages_is_not_activation(tmp_path, monkeypatch, capsys):
    args = pair(tmp_path, monkeypatch, guide="private prompt")
    assert context.main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["maintained_guide"]["verbatim_in_activation"] == {"direct": False, "library": False}
    args = pair(tmp_path / "empty", monkeypatch, guide="")
    assert context.main(args) == 1
    assert not json.loads(capsys.readouterr().out)["ok"]


def test_activation_rejects_replaced_or_unrelated_messages():
    message = {"role": "user", "type": "message", "content": [{"text": "body"}]}
    with pytest.raises(ValueError, match="append"):
        context._activation({"installed": [message], "active": [message]})
    with pytest.raises(ValueError, match="explicit skill"):
        context._activation({"installed": [], "active": [dict(message, role="assistant")]})


@pytest.mark.parametrize(
    "change,error",
    [
        ("triple", None),
        ("triple-drift", "outside explicit activation"),
        ("triple-reuse", "distinct workers"),
        ("triple-identical", "identical"),
        ("triple-missing", "omitted"),
    ],
)
def test_linked_and_inline_replay(tmp_path, monkeypatch, capsys, change, error):
    body = {"triple-missing": "absent", "triple-identical": "😀"}.get(change, "guide 😀")
    args = pair(tmp_path, monkeypatch, change, guide="---\nname: example\n---\n" + body)
    args.extend(["--compare-inline", str(tmp_path / "inline")])
    assert context.main(args) == int(error is not None)
    output = capsys.readouterr().out
    assert "private prompt" not in output
    result = json.loads(output)
    if error:
        assert error in result["error"]
    else:
        assert result["layouts"]["inline"]["activation_delta_vs_linked_bytes"] == 6
        assert context.main([arg for arg in args if arg != "--json"]) == 0
        assert "+6 bytes" in capsys.readouterr().out


def test_project_guidance_can_reverse_listing_savings(tmp_path, monkeypatch, capsys):
    args = pair(tmp_path, monkeypatch, "larger-project")
    assert context.main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["neutral_bytes_saved_by_library"] == 2
    assert result["bytes_saved_with_project_by_library"] == -1
    assert context.main(args[:-1]) == 0
    output = capsys.readouterr().out
    assert "Library savings in bytes (direct minus library)" in output
    assert "listing +2, with project guidance -1" in output
    assert "private prompt" not in output


@pytest.mark.parametrize(
    "change",
    [
        "neutral",
        "resources",
        "container",
        "installation",
        "listing",
        "missing",
        "replaced",
        "duplicate",
        "settings",
        "guide",
    ],
)
def test_disagreement_rejects_pair(tmp_path, monkeypatch, capsys, change):
    args = pair(tmp_path, monkeypatch, change)
    path = tmp_path / "library/client/01-requests.stdout.native"
    if change == "missing":
        path.unlink()
    elif change == "replaced":
        path.write_bytes(b"{}")
    elif change == "duplicate":
        path.with_name("02-requests.stdout.native").write_bytes(path.read_bytes())
    assert context.main(args) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False
