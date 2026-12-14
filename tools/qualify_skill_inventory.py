"""Exercise native skill discovery and request isolation without invoking a model."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from _trial_context import TrialContext, command, create_context
from _trial_prompt_peer import prompt_peer
from _trial_rpc import check_invocation, disabled_skills, skill_inventory_control
from _trial_transcript import strict_json
from qualify_trial_context import (
    MODEL,
    REASONING_EFFORT,
    capture,
    check,
    digest,
    exited_cleanly,
    initialize_fixture,
    semantic_messages,
)

USER = "inventory-user-9f31"
PROJECT = "inventory-project-8b62"
LATE = "inventory-late-ec51"
PROMPT = f"Read ${USER}, ${PROJECT}, and ${LATE} if available. Do not edit."
SUFFIX = " Check assumptions before answering."
MARKERS = ("USER_BODY_10539", "PROJECT_BODY_98702", "LATE_BODY_78261", "REPLACEMENT_BODY_51238")


class InventoryChanged(ValueError):
    """The declared catalog no longer describes the observed native skill state."""


@dataclass(frozen=True)
class Inventory:
    """Compare native metadata without retaining identifiers in published results."""

    names: tuple[str, ...]
    fingerprint: str
    enabled: int

    def require_disabled(self, observed: Inventory) -> None:
        """Reject changed discovery and any skill still available to the client."""
        if self.fingerprint != observed.fingerprint or self.names != observed.names or observed.enabled:
            raise InventoryChanged("Skill inventory changed or contains enabled entries")


def inventory(result: dict[str, Any], workspace: Path) -> Inventory:
    """Validate one force-reloaded catalog and bind every field except activation status."""
    if result.get("worker_stopped") is not True or not exited_cleanly(result.get("process")):
        raise ValueError("Skill discovery process did not finish cleanly")
    if result.keys() != {"worker_stopped", "process", "initialize", "inventory"}:
        raise ValueError("Unexpected skill control outcome")
    for key, expected_id in (("initialize", 1), ("inventory", 2)):
        reply = result[key]
        if (
            not isinstance(reply, dict)
            or set(reply) != {"id", "result"}
            or type(reply["id"]) is not int
            or reply["id"] != expected_id
            or not isinstance(reply["result"], dict)
        ):
            raise ValueError("Invalid skill protocol reply")
    rows = result["inventory"]["result"].get("data")
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ValueError("Expected one native skill catalog")
    row = rows[0]
    if row.get("cwd") != str(workspace) or row.get("errors") != [] or not isinstance(row.get("skills"), list):
        raise ValueError("Unusable workspace inventory")
    records = []
    paths: set[Path] = set()
    names: set[str] = set()
    enabled = 0
    for skill in row["skills"]:
        if not isinstance(skill, dict) or type(skill.get("enabled")) is not bool:
            raise ValueError("Invalid native skill record")
        path, name = skill.get("path"), skill.get("name")
        if (
            not isinstance(path, str)
            or not Path(path).is_absolute()
            or Path(path).name != "SKILL.md"
            or Path(path) in paths
            or not isinstance(name, str)
            or not name.strip()
            or not name.isprintable()
            or skill.get("scope") not in ("repo", "user")
            or skill.get("pluginId") is not None
        ):
            raise ValueError("Unexpected native skill identity")
        paths.add(Path(path))
        names.add(name)
        enabled += skill["enabled"]
        records.append(json.dumps({k: v for k, v in skill.items() if k != "enabled"}, sort_keys=True))
    fingerprint = hashlib.sha256(json.dumps(sorted(records)).encode()).hexdigest()
    return Inventory(tuple(sorted(names)), fingerprint, enabled)


def discover(context: TrialContext, parent: Path, names: tuple[str, ...] = ()) -> Inventory:
    """Remove local skill metadata as soon as the bounded discovery completes."""
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        observed = skill_inventory_control(context, Path(tmp) / "rpc", MODEL, REASONING_EFFORT, names)
        return inventory(observed, context.workspace)


def comparable(raw: bytes, profile: Path, prompt: str) -> str:
    """Normalize native session identities and the declared final prompt only."""
    body = strict_json(raw.decode())
    if not isinstance(body, dict) or not isinstance(body.get("client_metadata"), dict):
        raise ValueError("Missing native session metadata")
    meta = body["client_metadata"]
    turn = strict_json(meta["x-codex-turn-metadata"])
    if (
        body.get("model") != MODEL
        or body["reasoning"].get("effort") != REASONING_EFFORT
        or turn["model"] != MODEL
        or turn["reasoning_effort"] != REASONING_EFFORT
        or body.pop("prompt_cache_key") != turn["thread_id"]
        or turn["session_id"] != turn["thread_id"]
        or turn["turn_id"] != turn["root_turn_id"]
        or turn["window_id"] != turn["session_id"] + ":" + str(turn["window_number"])
        or turn["window_id"] != meta.pop("x-codex-window-id")
        or turn["installation_id"] != meta["x-codex-installation-id"]
        or type(turn.pop("turn_started_at_unix_ms")) is not int
    ):
        raise ValueError("Unexpected native session metadata")
    del turn["window_id"]
    for key in ("session_id", "thread_id", "turn_id", "root_turn_id", "context_window_id"):
        identity = turn.pop(key)
        if str(UUID(identity)) != identity or (key != "context_window_id" and identity != meta.pop(key)):
            raise ValueError("Inconsistent native session identifier")
    meta["x-codex-turn-metadata"] = turn
    if (
        not body.get("input")
        or not isinstance(body["input"], list)
        or not all(isinstance(item, dict) for item in body["input"])
    ):
        raise ValueError("Expected native messages")
    items = semantic_messages(body["input"], profile)
    if items[-1].get("role") != "user" or items[-1].get("content") != [{"type": "input_text", "text": prompt}]:
        raise ValueError("Expected the exact final user message")
    items[-1]["content"] = [{"type": "input_text", "text": PROMPT}]
    body["input"] = items
    return json.dumps(body, sort_keys=True)


def request(context: TrialContext, output: Path, frozen: Inventory | None, prompt: str) -> str:
    """Capture a scripted request and withhold the result on preflight or postflight drift."""
    if context.signin is not None:
        raise ValueError("Skill qualification requires an anonymous profile")
    if frozen is not None:
        frozen.require_disabled(discover(context, output.parent, frozen.names))
    with prompt_peer(MODEL) as peer:
        call = command(context, MODEL, REASONING_EFFORT, provider={"authentication": "none", "base_url": peer.endpoint})
        if frozen is not None:
            position = call.index("exec")
            call[position:position] = disabled_skills(frozen.names)
        call[-1] = prompt
        check_invocation(call)
        process = capture(context, call, output)
    if not exited_cleanly(process) or peer.rejected or not peer.request:
        raise ValueError("Native prompt capture failed")
    if frozen is not None:
        frozen.require_disabled(discover(context, output.parent, frozen.names))
    if frozen is None:
        return json.dumps(strict_json(peer.request.decode())["input"])
    return comparable(peer.request, Path(context.controller_environment["CODEX_HOME"]), prompt)


def put_skill(root: Path, name: str, marker: str) -> Path:
    """Install a synthetic skill only in a newly created control directory."""
    folder = root / name
    folder.mkdir(parents=True)
    file = folder / "SKILL.md"
    file.write_bytes(f"---\nname: {name}\ndescription: Synthetic inventory fixture.\n---\n\n{marker}\n".encode())
    return file


def qualify(qualification: Path) -> dict[str, Any]:
    """Run the positive, paired, replacement and inventory drift controls.

    Parameters
    ----------
    qualification : Path
        Current local model-free context qualification.

    Returns
    -------
    dict
        Aggregate observations with no local skills, paths or model scores.
    """
    record = qualification / "qualification.json"
    initial = digest(record)
    controller = digest(Path(__file__))
    if not check(qualification)["ok"]:
        raise ValueError("Native context qualification did not pass")
    admission = strict_json(record.read_text(encoding="utf-8"))
    cli, python, git = (Path(admission[key]).resolve(strict=True) for key in ("cli", "python", "git"))
    with tempfile.TemporaryDirectory(prefix="skill-inventory-") as raw:
        scratch = Path(raw).resolve(strict=True)
        workspace = scratch / "Fixture Ω"
        workspace.mkdir()
        initialize_fixture(git, workspace, scratch / "git")
        context = create_context(
            scratch / "ctrl", workspace, cli, python, tuple(dict.fromkeys((cli.parent, python.parent)))
        )
        profile = Path(context.controller_environment["CODEX_HOME"]) / "skills"
        original = discover(context, scratch)
        if set(original.names).intersection({USER, PROJECT, LATE}):
            raise ValueError("Fixture names collide with an existing skill")
        empty = request(context, scratch / "empty", original, PROMPT)
        user = put_skill(profile, USER, MARKERS[0])
        put_skill(workspace / ".agents/skills", PROJECT, MARKERS[1])
        frozen = discover(context, scratch)
        if not {USER, PROJECT}.issubset(frozen.names) or LATE in frozen.names:
            raise ValueError("Unexpected fixture inventory")
        positive = request(context, scratch / "positive", None, PROMPT)
        if not all(marker in positive for marker in MARKERS[:2]):
            raise ValueError("Positive control did not activate both scopes")
        baseline = request(context, scratch / "baseline", frozen, PROMPT)
        intervention = request(context, scratch / "intervention", frozen, PROMPT + SUFFIX)
        if baseline != empty or any(marker in baseline for marker in MARKERS):
            raise ValueError("A disabled skill contaminated the comparison")
        if intervention != baseline:
            raise ValueError("Matched prompts differ outside the intervention")
        # A body edit need not change skills/list metadata. Test actual suppression.
        user.write_bytes(user.read_bytes().replace(MARKERS[0].encode(), MARKERS[3].encode()))
        if MARKERS[3] not in request(context, scratch / "replacement-positive", None, PROMPT):
            raise ValueError("Replacement control did not activate")
        if request(context, scratch / "replacement", frozen, PROMPT) != baseline:
            raise ValueError("A replacement changed the baseline")
        user.parent.rename(profile / "moved")
        for label in ("relocated", "added"):
            if label == "added":
                (profile / "moved").rename(user.parent)
                put_skill(profile, LATE, MARKERS[2])
            destination = scratch / label
            try:
                request(context, destination, frozen, PROMPT)
            except InventoryChanged:
                if destination.exists():
                    raise ValueError("Drift detected only after prompt launch") from None
            else:
                raise ValueError("Changed inventory was accepted")
        updated = discover(context, scratch)
        if LATE not in updated.names or request(context, scratch / "refrozen", updated, PROMPT) != baseline:
            raise ValueError("Updated inventory did not restore the baseline")
    if (
        scratch.exists()
        or digest(record) != initial
        or digest(Path(__file__)) != controller
        or not check(qualification)["ok"]
    ):
        raise ValueError("Runtime evidence changed or fixture cleanup failed")
    return {
        "ok": True,
        "model_inferences": 0,
        "complete_trial_boundary_qualified": False,
        "initial_names": len(frozen.names),
        "updated_names": len(updated.names),
        "drift_rejected_before_launch": ["relocated", "added"],
        "matched_requests": ["empty", "baseline", "intervention", "replacement", "refrozen"],
        "cli_sha256": admission["cli_sha256"],
        "context_sha256": initial,
        "controller_sha256": controller,
    }


def build_parser() -> argparse.ArgumentParser:
    """Declare the required private qualification.

    Returns
    -------
    argparse.ArgumentParser
        Parser for this local control.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qualification", required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run skill inventory qualification without opening model admission.

    Parameters
    ----------
    argv : list[str] or None
        Optional explicit arguments.

    Returns
    -------
    int
        Zero only when every control passed.
    """
    args = build_parser().parse_args(argv)
    try:
        report = qualify(args.qualification.resolve(strict=True))
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError) as error:
        report = {"ok": False, "error": str(error), "model_inferences": 0, "complete_trial_boundary_qualified": False}
    print(
        json.dumps(report, indent=2)
        if args.json
        else "Skill inventory controls " + ("passed" if report["ok"] else "failed")
    )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
