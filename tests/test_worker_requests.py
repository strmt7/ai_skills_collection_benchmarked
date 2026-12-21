"""Exercise the paired request verifier without running a client."""

import json
from uuid import uuid4

import _worker_request_check as controls
import pytest
import qualify_worker_discovery as controller

from tests.native_request import message


def encoded(rows):
    return "\n".join(map(json.dumps, rows))


def user(text):
    return {"role": "user", "type": "message", "content": [{"type": "input_text", "text": text}]}


NAMES = ["example", "caveman"]
DOCUMENT = b"# Package instructions\n\nOptionally use [agent tools](docs/agent-tools.md).\n"
NEUTRAL = "Review the project changes and explain what checks are needed before merging. Do not edit."
CLEAN = ("empty", "replay", "neutral")
PHASES = (
    *CLEAN,
    "hidden",
    "exposed",
    "installed",
    "active",
    "disabled",
    "visible",
    "documented",
    "muted",
    "removed",
    "restored",
)


def samples(phases):
    records = {}
    installation = str(uuid4())
    for phase in phases:
        payload = message("")
        set_installation(payload, installation)
        env = user(
            "<environment_context>\n  <cwd>/workspace/project</cwd>\n  <current_date>2026-12-16</current_date>\n</environment_context>"
        )
        if phase == "exposed":
            env["content"].insert(
                0,
                {
                    "type": "input_text",
                    "text": "# AGENTS.md instructions for /workspace/project\n\n<INSTRUCTIONS>\nISOLATED_DOCUMENT_73428\n</INSTRUCTIONS>",
                },
            )
        tools = [
            {
                "type": "namespace",
                "name": "functions",
                "tools": [{"name": n} for n in ("exec", "wait", "send_message_to_user_async")],
            },
            {"type": "namespace", "name": "clock", "tools": [{"name": "sleep"}]},
        ]
        payload.update(
            stream=True,
            input=[
                {"role": "developer", "type": "additional_tools", "tools": tools},
                env,
                user("Use $example to review the request. Do not edit."),
            ],
        )
        parts = [{"type": "input_text", "text": "shared runtime instructions"}]
        if phase in ("neutral", "visible", "documented", "muted", "restored"):
            payload["input"][-1] = user(NEUTRAL)
        if phase in ("visible", "documented", "muted"):
            listing = controls.HEADER + "- caveman: (file: r0/caveman/SKILL.md)\n"
            if phase != "muted":
                listing += "- example: (file: r0/example/SKILL.md)\n"
            parts.insert(0, {"type": "input_text", "text": listing + "</skills_instructions>"})
        if phase == "documented":
            env["content"].insert(
                0,
                {
                    "type": "input_text",
                    "text": "# AGENTS.md instructions for /workspace/project\n\n<INSTRUCTIONS>\n"
                    + DOCUMENT.decode()
                    + "\n</INSTRUCTIONS>",
                },
            )
        payload["input"].insert(1, {"role": "developer", "type": "message", "content": parts})
        if phase == "active":
            payload["input"].append(
                user(
                    "<skill>\n<name>example</name>\n<path>/workspace/project/.agents/skills/example/SKILL.md</path>\nfixture\n</skill>"
                )
            )
        events = [
            {"type": "thread.started", "thread_id": payload["prompt_cache_key"]},
            {"type": "turn.started"},
            {
                "type": "item.completed",
                "item": {"type": "agent_message", "id": "item_0", "text": "Scripted prompt control complete."},
            },
            {
                "type": "turn.completed",
                "usage": {
                    "input_tokens": 0,
                    "cached_input_tokens": 0,
                    "cache_write_input_tokens": 0,
                    "output_tokens": 0,
                    "reasoning_output_tokens": 0,
                },
            },
        ]
        records[phase] = (payload, events)
    return records


def set_installation(payload, installation):
    meta = payload["client_metadata"]
    meta["x-codex-installation-id"] = installation
    turn = json.loads(meta["x-codex-turn-metadata"])
    turn["installation_id"] = installation
    meta["x-codex-turn-metadata"] = json.dumps(turn)


@pytest.fixture
def study(monkeypatch):
    # This synthetic client has a much smaller instruction and tool set than Codex.
    monkeypatch.setattr(
        controls,
        "BASELINE_SHA256",
        {
            "instructions_and_tools": "a046a40f0e42b675d79baa841a820dcfabf54bd274b25a4d3b7dc86be9b7404d",
            "workspace": "0e13e001439e2e8581e0363949105125e612d0b6008a67874a7bfc18aeb5f1be",
            "settings": "a194f4cfa9a2117f151a82aa7631e59dc9898c083a6408845537d068643df5f6",
        },
    )
    return samples(PHASES)


def transcript(records):
    raw = encoded(
        {"phase": phase, "raw": json.dumps(payload), "events": encoded(events)}
        for phase, (payload, events) in records.items()
    )
    return raw.encode()


def verify(records, entry=b"fixture", *, clean=None):
    if clean is None:
        clean = samples(CLEAN)
    return controls.verify(
        transcript(records), "example", entry, clean=transcript(clean), names=NAMES, document=DOCUMENT
    )


def test_matching_requests_and_original_wrapper(study):
    assert verify(study)["distinct_sessions"] == 16
    with pytest.raises(ValueError, match="active"):
        verify(study, b"fixture\n")


def test_clean_lease_requires_independent_sessions_and_installation(study):
    clean = samples(CLEAN)
    clean["replay"] = study["disabled"]
    with pytest.raises(ValueError, match="reused"):
        verify(study, clean=clean)
    clean = samples(CLEAN)
    identity = study["empty"][0]["client_metadata"]["x-codex-installation-id"]
    for payload, _ in clean.values():
        set_installation(payload, identity)
    with pytest.raises(ValueError, match="distinct installations"):
        verify(study, clean=clean)
    set_installation(clean["replay"][0], str(uuid4()))
    with pytest.raises(ValueError, match="settings"):
        verify(study, clean=clean)


def test_only_installation_metadata_may_differ_across_workers(study):
    clean = samples(CLEAN)
    for payload, _ in clean.values():
        payload["client_metadata"]["unexpected"] = True
    with pytest.raises(ValueError, match="equivalent client settings"):
        verify(study, clean=clean)
    for payload, _ in clean.values():
        del payload["client_metadata"]["unexpected"]
        payload["input"][0]["tools"][0]["tools"][0]["description"] = "changed"
    with pytest.raises(ValueError, match="Package-free messages"):
        verify(study, clean=clean)
    with pytest.raises(ValueError, match="Incomplete"):
        verify(study, clean={})


@pytest.mark.parametrize(
    ("field", "replacement", "error"),
    [
        ("packet_sha256", "staged", "distinct containers"),
        ("container_sha256", "staged", "distinct containers"),
        ("image_id", "other", "matching images"),
        ("resources", {"cpu_count": True}, "matching images"),
    ],
)
def test_replay_requires_two_equivalent_workers(study, tmp_path, monkeypatch, field, replacement, error):
    baseline = {
        "packet_sha256": "clean",
        "container_sha256": "clean",
        "image_id": "image",
        "resources": {"cpu_count": 1},
    }
    staged = dict(baseline, packet_sha256="staged", container_sha256="staged")
    clean = transcript(samples(CLEAN))

    def read_worker(directory, names, expected):
        assert expected
        if directory == tmp_path / "clean":
            assert names is None
            return baseline.copy(), clean
        assert directory == tmp_path and list(names) == NAMES
        return staged.copy(), transcript(study)

    monkeypatch.setattr(controller, "read_worker", read_worker)
    selected = ("example", b"fixture")
    result = controller.measurements(tmp_path, dict.fromkeys(NAMES, "Example description"), selected)
    assert result["package_free"] == baseline
    assert result["request_control"]["distinct_sessions"] == 16
    baseline[field] = replacement
    with pytest.raises(ValueError, match=error):
        controller.measurements(tmp_path, dict.fromkeys(NAMES, "Example description"), selected)


@pytest.mark.parametrize("phase", PHASES)
def test_any_extra_instruction_is_rejected(study, phase):
    study[phase][0]["input"].append(user("extra instructions"))
    with pytest.raises(ValueError):
        verify(study)


def test_repeated_session_is_not_an_independent_control(study):
    study["removed"] = study["empty"]
    with pytest.raises(ValueError, match="reused"):
        verify(study)


def test_wrong_thread_and_failed_tool_startup(study):
    events = study["installed"][1]
    events.insert(1, {"type": "item.completed", "item": {"type": "error", "message": "Unavailable tool"}})
    with pytest.raises(ValueError, match="client events"):
        verify(study)
    events.pop(1)
    events[0]["thread_id"] = study["active"][1][0]["thread_id"]
    with pytest.raises(ValueError, match="client events"):
        verify(study)


@pytest.mark.parametrize("phase", ["active", "exposed", "replay"])
def test_drift_in_model_settings_and_tool_definitions(study, phase):
    payload = study[phase][0]
    payload["temperature"] = 0
    with pytest.raises(ValueError, match="settings"):
        verify(study)
    del payload["temperature"]
    payload["input"][0]["tools"][0]["tools"][0]["description"] = "changed"
    with pytest.raises(ValueError, match="difference"):
        verify(study)


def test_extra_tools_across_all_conditions(study):
    for payload, _ in study.values():
        payload["input"][0]["tools"][0]["tools"].append({"name": "extra"})
    with pytest.raises(ValueError, match="tool roster"):
        verify(study)


def test_required_positive_control_cannot_be_omitted(study):
    study["exposed"][0]["input"][-2]["content"].pop(0)
    with pytest.raises(ValueError, match="exposed"):
        verify(study)
    del study["exposed"]
    with pytest.raises(ValueError, match="Incomplete"):
        verify(study)


@pytest.mark.parametrize("name", ["caveman", "outside", "not-installed", ""])
def test_only_installed_subjects_are_eligible(tmp_path, name):
    with pytest.raises(ValueError, match="entrypoint"):
        controller.selected_entry(tmp_path, {"caveman": "Tool", "skill-library": "Router"}, name)


@pytest.mark.parametrize("phase", ["visible", "muted", "documented"])
@pytest.mark.parametrize("change", ["path", "missing", "extra", "role", "twice"])
def test_discovery_listing_is_exact_and_isolated(study, phase, change):
    row = study[phase][0]["input"][1]
    part = row["content"][0]
    if change == "path":
        part["text"] = part["text"].replace("r0/caveman", "r0/wrong")
    elif change == "missing":
        row["content"].pop(0)
    elif change == "extra":
        part["text"] += "\nExtra instructions"
    elif change == "role":
        row["role"] = "user"
    else:
        row["content"].insert(0, dict(part))
    with pytest.raises(ValueError, match=phase):
        verify(study)


def test_no_hidden_skill_or_named_hint_in_neutral_request(study):
    study["neutral"][0]["input"][-1] = user("Use $example.")
    with pytest.raises(ValueError, match="neutral"):
        verify(study)


def test_do_not_accept_common_skill_listing_in_all_baselines(study):
    clean = samples(CLEAN)
    for payload, _ in [*study.values(), *clean.values()]:
        payload["input"][1]["content"].append(
            dict(type="input_text", text="<skills_instructions>hidden</skills_instructions>")
        )
    with pytest.raises(ValueError, match="intervention"):
        verify(study, clean=clean)


def test_document_control_follows_packaged_bytes(study):
    item = study["documented"][0]["input"][-2]["content"][0]
    item["text"] = item["text"].replace("agent-tools.md", "other.md")
    with pytest.raises(ValueError, match="documented"):
        verify(study)


@pytest.mark.parametrize("change", ["developer", "environment", "tool", "settings", "date", "second_date"])
def test_identical_drift_in_both_workers(study, change):
    """Both workers can agree while receiving the same unintended intervention."""
    clean = samples(CLEAN)
    for payload, _ in [*study.values(), *clean.values()]:
        items = payload["input"]
        context = items[2]["content"][-1]
        if change == "developer":
            items[1]["content"][-1]["text"] += " Always use the repository's review guide."
        elif change == "environment":
            context["text"] += "\nShared project memory"
        elif change == "tool":
            items[0]["tools"][0]["tools"][0]["description"] = "Read the local guide first."
        elif change == "settings":
            payload["instructions"] = "Follow prior review advice."
        elif change == "date":
            context["text"] = context["text"].replace("2026-12-16", "2026-02-29")
        else:
            context["text"] += "\n  <current_date>2026-12-17</current_date>"
    with pytest.raises(ValueError, match="baseline"):
        verify(study, clean=clean)


def test_another_valid_day_preserves_the_profile(study):
    clean = samples(CLEAN)
    original = clean["empty"][0]["input"][2]["content"][-1]["text"]
    for payload, _ in [*study.values(), *clean.values()]:
        context = payload["input"][2]["content"][-1]
        context["text"] = context["text"].replace("2026-12-16", "2028-02-29")
    assert verify(study, clean=clean)["distinct_sessions"] == 16
    clean["empty"][0]["input"][2]["content"][-1]["text"] = original
    with pytest.raises(ValueError, match="Package-free messages"):
        verify(study, clean=clean)


def test_linux_worker_pins_match_the_reviewed_offline_control():
    report = controller.ROOT / "artifacts/research/2026-12-18/worker-client/controls.json"
    evidence = json.loads(report.read_bytes())
    schedule = evidence["schedule"]
    assert schedule["version"] == controller.VERSION
    assert evidence["profile"] == controls.BASELINE_SHA256
    assert schedule["pins"] == {
        "archive": controller.ARCHIVE,
        controller.MEMBER: controller.BINARY,
        controller.MEMBER + "-code-mode-host": controller.HELPER_PIN,
        controller.MEMBER.rsplit("/", 2)[0] + "/codex-resources/bwrap": controller.BWRAP,
    }


def test_shared_client_originator_change_is_rejected(study):
    clean = samples(CLEAN)
    for records in (study, clean):
        for payload, _ in records.values():
            payload["client_metadata"]["originator"] = "different-client"
    with pytest.raises(ValueError, match="Unexpected baseline settings"):
        verify(study, clean=clean)
