"""Exercise native skill discovery and request isolation without invoking a model."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from ctypes import wintypes as w
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _trial_context import TrialContext, command, create_context
from _trial_prompt_peer import prompt_peer
from _trial_rpc import check_invocation, skill_control_options, skill_inventory_control
from _trial_transcript import strict_json
from _windows_appcontainer import Native, last_error, require, win_error
from _windows_directory_reader import directory_entries
from _windows_submission_reader import WorkspaceReader
from _windows_trial_process import WAIT_TIMEOUT
from qualify_trial_context import (
    MODEL,
    REASONING_EFFORT,
    capture,
    check,
    comparable_settings,
    digest,
    exited_cleanly,
    initialize_fixture,
    semantic_messages,
)

# File names, directory names, attributes, size and last write.
NAME_CHANGES = 0x01 | 0x02
CHANGE_FILTER = NAME_CHANGES | 0x04 | 0x08 | 0x10
PROJECT_LAYER = "inventory-project-layer-956a"
LAYER_MARKER = "PROJECT_LAYER_BODY_9458"
TRANSIENT = "inventory-unmentioned-389a"
GLOBAL_FILES = ("AGENTS.md", "AGENTS.override.md")
USER = "inventory-user-9f31"
PROJECT = "inventory-project-8b62"
LATE = "inventory-late-ec51"
PROMPT = f"Read ${USER}, ${PROJECT}, ${PROJECT_LAYER}, and ${LATE} if available. Do not edit."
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
    owned: tuple[tuple[int, str], ...] = ()
    outside: tuple[tuple[str, str], ...] = ()
    outside_enabled: frozenset[str] = frozenset()

    def outside_counts(self) -> dict[str, int]:
        """Aggregate external entries by admitted scope without publishing identities."""
        return {scope: sum(source == scope for _, source in self.outside) for scope in ("user", "repo")}

    def require_fixtures(self, observed: Inventory, expected: set[str]) -> None:
        """Permit only the intended fixture additions to the original discovery."""
        if (
            observed.outside != self.outside
            or observed.outside_enabled != self.outside_enabled
            or set(observed.names) != set(self.names) | expected
            or len(observed.owned) != len(expected)
            or observed.enabled != self.enabled + len(expected)
        ):
            raise InventoryChanged("Unexpected fixture inventory or outside discovery drift")

    def require_disabled(self, observed: Inventory) -> None:
        """Reject changed discovery and any skill still available to the client."""
        if (
            self.fingerprint != observed.fingerprint
            or self.names != observed.names
            or self.owned != observed.owned
            or self.outside != observed.outside
            or observed.enabled
        ):
            raise InventoryChanged("Skill inventory changed or contains enabled entries")


def inventory(result: dict[str, Any], workspace: Path, *, roots: tuple[Path, ...] = ()) -> Inventory:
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
    records: dict[Path, tuple[str, str, bool]] = {}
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
            or Path(path) in records
            or not isinstance(name, str)
            or not name.strip()
            or not name.isprintable()
            or skill.get("scope") not in ("repo", "user")
            or skill.get("pluginId") is not None
        ):
            raise ValueError("Unexpected native skill identity")
        if ".." in Path(path).parts:
            raise ValueError("Invalid native skill path")
        names.add(name)
        enabled += skill["enabled"]
        record = json.dumps({k: v for k, v in skill.items() if k != "enabled"}, sort_keys=True)
        records[Path(path)] = (hashlib.sha256(record.encode()).hexdigest(), skill["scope"], skill["enabled"])
    fingerprint = hashlib.sha256("".join(sorted(digest for digest, _, _ in records.values())).encode()).hexdigest()
    # Store only relative paths inside disposable fixtures. Unrelated paths are
    # fingerprinted with the catalog but never opened or watched by the controller.
    owned = []
    outside = []
    outside_enabled = set()
    for path, (digest_value, scope, active) in records.items():
        for index, root in enumerate(roots):
            if path.is_relative_to(root):
                owned.append((index, path.relative_to(root).as_posix()))
                break
        else:
            outside.append((digest_value, scope))
            if active:
                outside_enabled.add(digest_value)
    return Inventory(
        tuple(sorted(names)),
        fingerprint,
        enabled,
        tuple(sorted(owned)),
        tuple(sorted(outside)),
        frozenset(outside_enabled),
    )


def discover(context: TrialContext, parent: Path, names: tuple[str, ...] = ()) -> Inventory:
    """Remove local skill metadata as soon as the bounded discovery completes."""
    roots = skill_roots(context)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        observed = skill_inventory_control(context, Path(tmp) / "rpc", MODEL, REASONING_EFFORT, names)
        return inventory(observed, context.workspace, roots=roots)


def comparable(raw: bytes, profile: Path, prompt: str) -> str:
    """Normalize native session identities and the declared final prompt only."""
    body = strict_json(raw.decode())
    if not isinstance(body, dict):
        raise ValueError("Invalid native request")
    settings = comparable_settings(body)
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
    return json.dumps([settings, items], sort_keys=True, allow_nan=False)


class InstructionDirectoryChanged(InventoryChanged):
    """A watched instruction directory changed, even if both snapshots agree."""

    def __init__(self, directory: Path) -> None:
        super().__init__("An instruction directory changed during the request")
        self.directory = directory


def skill_roots(context: TrialContext) -> tuple[Path, ...]:
    """Select only the anonymous controller's own fixture directories."""
    profile = context.home / "profile"
    if context.signin is not None or context.controller_environment.get("CODEX_HOME") != str(profile):
        raise ValueError("Skill qualification requires an anonymous profile")
    return profile / "skills", profile / ".agents", context.workspace / ".agents", context.workspace / ".codex"


@contextmanager
def unchanged_trees(roots: tuple[Path, ...], *, recursive: bool = True) -> Iterator[list[WorkspaceReader]]:
    """Latch native changes until both snapshots and the scripted request finish."""
    native = Native()
    start = native.function("kernel", "FindFirstChangeNotificationW", [w.LPCWSTR, w.BOOL, w.DWORD], w.HANDLE)
    close = native.function("kernel", "FindCloseChangeNotification", [w.HANDLE], w.BOOL)
    wait = native.function("kernel", "WaitForSingleObject", [w.HANDLE, w.DWORD], w.DWORD)

    def release(handle: int) -> None:
        require(close(handle))

    with ExitStack() as stack:
        handles = []
        readers = []
        for root in roots:
            # Notifications cover descendants. Hold the root against replacement.
            readers.append(stack.enter_context(WorkspaceReader(root, enumerate_directories=recursive)))
            handle = start(str(root), recursive, CHANGE_FILTER if recursive else NAME_CHANGES)
            require(handle and handle != w.HANDLE(-1).value)
            stack.callback(release, handle)
            handles.append(handle)
        yield readers
        for root, handle in zip(roots, handles, strict=True):
            status = wait(handle, 0)
            if status == 0:
                raise InstructionDirectoryChanged(root)
            if status != WAIT_TIMEOUT:
                raise win_error(last_error())


def pin_fixture_resources(readers: list[WorkspaceReader]) -> set[tuple[int, str]]:
    """Hold the anonymous fixture files before even the first skill discovery.

    Parameters
    ----------
    readers : list[WorkspaceReader]
        Readers for the four disposable directories already under observation.

    Returns
    -------
    set[tuple[int, str]]
        Root index and relative path for every held file. Shared locations
        and unrelated profile contents are outside this exercise.

    Raises
    ------
    ValueError
        A fixture is ambiguous, exceeds the bounded fixture budget or cannot
        be opened without a concurrent writer.
    """
    held: set[tuple[int, str]] = set()
    remaining_entries = 1024
    remaining_bytes = 1024 * 1024
    for index, reader in enumerate(readers):
        pending = [""]
        while pending:
            directory = pending.pop()
            entries = directory_entries(
                reader, directory, max_entries=remaining_entries, max_name_bytes=remaining_bytes
            )
            remaining_entries -= len(entries)
            identities: set[str] = set()
            for entry in entries:
                name = f"{directory}/{entry.name}" if directory else entry.name
                remaining_bytes -= len(name.encode("utf-8"))
                if remaining_bytes < 0 or name.count("/") >= 32:
                    raise ValueError("Skill fixture exceeds path budget")
                key = entry.name.casefold()
                if key in identities or entry.attributes & 0x400:
                    raise ValueError("Ambiguous skill fixture or reparse point")
                identities.add(key)
                if entry.attributes & 0x10:
                    pending.append(name)
                else:
                    _, _, size = reader.open_file_metadata(name)
                    if size != entry.size:
                        raise InventoryChanged("Fixture changed before observation")
                    held.add((index, name))
    return held


@contextmanager
def guarded_inventory(context: TrialContext, parent: Path, frozen: Inventory) -> Iterator[None]:
    """Keep the disposable roots under observation across both native reloads."""
    roots = skill_roots(context)
    profile = context.home / "profile"
    with unchanged_trees((profile,), recursive=False), unchanged_trees(roots) as readers:
        # A global instruction has to appear by name. Ordinary profile state
        # can receive writes even when no instruction has been installed.
        for name in GLOBAL_FILES:
            try:
                (profile / name).lstat()
            except FileNotFoundError:
                continue
            raise InventoryChanged("An anonymous profile contains global instructions")
        held = pin_fixture_resources(readers)
        current = discover(context, parent, frozen.names)
        frozen.require_disabled(current)
        if not held.issuperset(current.owned):
            raise InventoryChanged("Discovered a skill outside the held fixture files")
        yield
        frozen.require_disabled(discover(context, parent, frozen.names))


def capture_prompt(context: TrialContext, output: Path, names: tuple[str, ...], prompt: str) -> bytes:
    """Capture a single anonymous client request at the local scripted endpoint."""
    if context.signin is not None:
        raise ValueError("Skill qualification requires an anonymous profile")
    with prompt_peer(MODEL) as peer:
        call = command(context, MODEL, REASONING_EFFORT, provider={"authentication": "none", "base_url": peer.endpoint})
        position = call.index("exec")
        call[position:position] = skill_control_options(context, names)
        call[-1] = prompt
        check_invocation(call)
        process = capture(context, call, output)
    if not exited_cleanly(process) or peer.rejected or not peer.request:
        raise ValueError("Native prompt capture failed")
    return peer.request


def request(context: TrialContext, output: Path, frozen: Inventory | None, prompt: str) -> str:
    """Withhold the captured request on either inventory or directory drift."""
    if frozen is None:
        return json.dumps(strict_json(capture_prompt(context, output, (), prompt).decode())["input"])
    with guarded_inventory(context, output.parent, frozen):
        raw = capture_prompt(context, output, frozen.names, prompt)
    return comparable(raw, Path(context.controller_environment["CODEX_HOME"]), prompt)


def put_skill(root: Path, name: str, marker: str) -> Path:
    """Install a synthetic skill only in a newly created control directory."""
    folder = root / name
    folder.mkdir(parents=True)
    file = folder / "SKILL.md"
    file.write_bytes(f"---\nname: {name}\ndescription: Synthetic inventory fixture.\n---\n\n{marker}\n".encode())
    return file


def exercise_transient(context: TrialContext, parent: Path, frozen: Inventory, baseline: str) -> int:
    """Require rejection when a temporary, unmentioned skill leaves no catalog delta."""
    roots = skill_roots(context)
    for index, root in enumerate(roots):
        try:
            with guarded_inventory(context, parent, frozen):
                folder = root / "skills" if root.name in {".agents", ".codex"} else root
                temporary = put_skill(folder, TRANSIENT, "Temporary control")
                try:
                    raw = capture_prompt(context, parent / f"temporary-{index}", frozen.names, PROMPT)
                finally:
                    temporary.unlink()
                    temporary.parent.rmdir()
                if comparable(raw, context.home / "profile", PROMPT) != baseline:
                    raise ValueError("The transient control changed the request itself")
        except InstructionDirectoryChanged as error:
            if error.directory != root:
                raise
            continue
        raise ValueError("A transient skill escaped detection")
    return len(roots)


def exercise_global(context: TrialContext, parent: Path, frozen: Inventory) -> list[str]:
    """Confirm each transient global instruction reaches the client and invalidates capture."""
    marker = "INVENTORY_TEMPORARY_GLOBAL_f27c"
    profile = context.home / "profile"
    rejected = []
    for name in GLOBAL_FILES:
        path = profile / name
        try:
            with guarded_inventory(context, parent, frozen):
                with path.open("x", encoding="utf-8") as file:
                    file.write(marker + "\n")
                try:
                    raw = capture_prompt(context, parent / f"temporary-{name}", frozen.names, PROMPT)
                finally:
                    path.unlink()
                if marker not in comparable(raw, profile, PROMPT):
                    raise ValueError("The temporary global instruction did not activate")
        except InstructionDirectoryChanged as error:
            if error.directory != profile:
                raise
            rejected.append(name)
        else:
            raise ValueError("A temporary global instruction escaped detection")
    return rejected


def qualify(qualification: Path) -> dict[str, Any]:
    """Run positive, paired, transient, replacement and inventory drift controls.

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
        (context.home / "sqlite").mkdir()
        for root in skill_roots(context):
            root.mkdir(exist_ok=True)
            if root.name in {".agents", ".codex"}:
                (root / "skills").mkdir(exist_ok=True)
        original = discover(context, scratch)
        if original.owned or set(original.names).intersection({USER, PROJECT, PROJECT_LAYER, LATE, TRANSIENT}):
            raise ValueError("Fixture names collide with an existing skill")
        # The first exec initializes client state in the disposable profile.
        # Compare its complete normalized request to a fully guarded replay.
        disabled = discover(context, scratch, original.names)
        original.require_disabled(disabled)
        startup = capture_prompt(context, scratch / "startup", original.names, PROMPT)
        empty = request(context, scratch / "empty", original, PROMPT)
        if comparable(startup, context.home / "profile", PROMPT) != empty:
            raise ValueError("The initial client request differs from the guarded replay")
        user = put_skill(profile, USER, MARKERS[0])
        put_skill(workspace / ".agents/skills", PROJECT, MARKERS[1])
        put_skill(workspace / ".codex/skills", PROJECT_LAYER, LAYER_MARKER)
        frozen = discover(context, scratch)
        fixture_names = {USER, PROJECT, PROJECT_LAYER}
        original.require_fixtures(frozen, fixture_names)
        positive = request(context, scratch / "positive", None, PROMPT)
        if not all(marker in positive for marker in (*MARKERS[:2], LAYER_MARKER)):
            raise ValueError("Positive control did not activate all three skill locations")
        baseline = request(context, scratch / "baseline", frozen, PROMPT)
        intervention = request(context, scratch / "intervention", frozen, PROMPT + SUFFIX)
        if baseline != empty or any(marker in baseline for marker in (*MARKERS, LAYER_MARKER)):
            raise ValueError("A disabled skill contaminated the comparison")
        if intervention != baseline:
            raise ValueError("Matched prompts differ outside the intervention")
        transient = exercise_transient(context, scratch, frozen, baseline)
        globals_rejected = exercise_global(context, scratch, frozen)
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
        original.require_fixtures(updated, fixture_names | {LATE})
        if request(context, scratch / "refrozen", updated, PROMPT) != baseline:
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
        "discovered_outside_watched_trees": len(frozen.outside),
        "outside_by_scope": original.outside_counts(),
        "outside_enabled_before_controls": len(original.outside_enabled),
        "outside_enabled_with_controls": len(disabled.outside_enabled),
        "protected_fixture_entrypoints": len(frozen.owned),
        "drift_rejected_before_launch": ["relocated", "added"],
        "transient_changes_rejected": transient,
        "global_changes_rejected": globals_rejected,
        "matched_requests": ["startup", "empty", "baseline", "intervention", "replacement", "refrozen"],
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
