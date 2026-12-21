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
from typing import Any, Literal, NamedTuple

from _trial_context import TrialContext, command, create_context
from _trial_prompt_peer import prompt_peer
from _trial_rpc import check_invocation, skill_control_options, skill_inventory_control
from _trial_signin import home_identity, profile_context_issues
from _trial_transcript import strict_json
from _windows_appcontainer import Native, checked_path, last_error, require, win_error
from _windows_directory_reader import directory_entries
from _windows_submission_reader import WorkspaceReader
from _windows_trial_process import WAIT_TIMEOUT, verify_active_process_limit_observation
from qualify_trial_context import (
    MODEL,
    REASONING_EFFORT,
    SKILL_CAPTURE_PROCESS_LIMIT,
    RequestIds,
    capture,
    check,
    comparable_settings,
    digest,
    exited_cleanly,
    initialize_fixture,
    semantic_messages,
    sources,
)

# File names, directory names, attributes, size and last write.
NAME_CHANGES = 0x01 | 0x02
CHANGE_FILTER = NAME_CHANGES | 0x04 | 0x08 | 0x10
PROJECT_LAYER = "inventory-project-layer-956a"
LAYER_MARKER = "PROJECT_LAYER_BODY_9458"
TRANSIENT = "inventory-unmentioned-389a"
INSTRUCTION_FILES = ("AGENTS.md", "AGENTS.override.md")
USER = "inventory-user-9f31"
PROJECT = "inventory-project-8b62"
LATE = "inventory-late-ec51"
PROMPT = f"Read ${USER}, ${PROJECT}, ${PROJECT_LAYER}, and ${LATE} if available. Do not edit."
SUFFIX = " Check assumptions before answering."
MARKERS = ("USER_BODY_10539", "PROJECT_BODY_98702", "LATE_BODY_78261", "REPLACEMENT_BODY_51238")


class ContextSourcesChanged(ValueError):
    """The recorded controller sources no longer match the runnable checkout."""


class SkillLoadError(ValueError):
    """Report only fixed diagnostics, never the client's paths or stderr text."""


class InventoryChanged(ValueError):
    """The declared catalog no longer describes the observed native skill state."""


class Fixture(NamedTuple):
    """Expected identity within an indexed disposable skill root."""

    root: int
    path: str
    name: str
    scope: str


FIXTURES = frozenset(
    {
        Fixture(0, f"{USER}/SKILL.md", USER, "user"),
        Fixture(2, f"skills/{PROJECT}/SKILL.md", PROJECT, "repo"),
        Fixture(3, f"skills/{PROJECT_LAYER}/SKILL.md", PROJECT_LAYER, "repo"),
    }
)
LATE_FIXTURE = Fixture(0, f"{LATE}/SKILL.md", LATE, "user")


@dataclass(frozen=True)
class Inventory:
    """Compare native metadata without retaining identifiers in published results."""

    names: tuple[str, ...]
    fingerprint: str
    enabled: int
    owned: tuple[Fixture, ...] = ()
    outside: tuple[tuple[str, str], ...] = ()
    outside_enabled: frozenset[str] = frozenset()
    owned_enabled: frozenset[Fixture] = frozenset()
    owned_descriptions: frozenset[tuple[Fixture, str]] = frozenset()

    def require_descriptions(self, expected: dict[Fixture, str]) -> None:
        """Match every owned routing description without publishing client metadata."""
        if self.owned_descriptions != frozenset(expected.items()):
            raise InventoryChanged("Unexpected skill description")

    def outside_counts(self) -> dict[str, int]:
        """Aggregate external entries by admitted scope without publishing identities."""
        return {scope: sum(source == scope for _, source in self.outside) for scope in ("user", "repo")}

    def require_fixtures(self, observed: Inventory, expected: frozenset[Fixture]) -> None:
        """Permit only the intended fixture additions to the original discovery."""
        if (
            observed.outside != self.outside
            or observed.outside_enabled != self.outside_enabled
            or observed.owned != tuple(sorted(expected))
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


def inventory(
    result: dict[str, Any],
    workspace: Path,
    *,
    roots: tuple[Path, ...] = (),
) -> Inventory:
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
    records: dict[Path, tuple[str, str, bool, str, object]] = {}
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
        records[Path(path)] = (
            hashlib.sha256(record.encode()).hexdigest(),
            skill["scope"],
            skill["enabled"],
            name,
            skill.get("description"),
        )
    fingerprint = hashlib.sha256("".join(sorted(record[0] for record in records.values())).encode()).hexdigest()
    # Store only relative paths inside disposable fixtures. Unrelated paths are
    # fingerprinted with the catalog but never opened or watched by the controller.
    owned = []
    owned_enabled = set()
    descriptions = set()
    outside = []
    outside_enabled = set()
    for path, (digest_value, scope, active, name, description) in records.items():
        for index, root in enumerate(roots):
            if path.is_relative_to(root):
                fixture = Fixture(index, path.relative_to(root).as_posix(), name, scope)
                owned.append(fixture)
                if isinstance(description, str):
                    descriptions.add((fixture, description))
                if active:
                    owned_enabled.add(fixture)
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
        frozenset(owned_enabled),
        frozenset(descriptions),
    )


def fixture_description(name: str) -> str:
    """Give each control a distinct routing signal without revealing its body marker."""
    return f"Synthetic inventory fixture for {name}."


def discover(
    context: TrialContext,
    parent: Path,
    names: tuple[str, ...] = (),
) -> Inventory:
    """Remove local skill metadata as soon as the bounded discovery completes."""
    roots = skill_roots(context)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        observed = skill_inventory_control(context, Path(tmp) / "rpc", MODEL, REASONING_EFFORT, names)
        return inventory(observed, context.workspace, roots=roots)


def native_request(raw: bytes, profile: Path, seen: RequestIds) -> tuple[str, list[dict[str, Any]]]:
    """Validate identities across all conditions before normalizing the native messages."""
    body = strict_json(raw.decode())
    if not isinstance(body, dict):
        raise ValueError("Invalid native request")
    settings = comparable_settings(body, seen)
    if (
        not body.get("input")
        or not isinstance(body["input"], list)
        or not all(isinstance(item, dict) for item in body["input"])
    ):
        raise ValueError("Expected native messages")
    return settings, semantic_messages(body["input"], profile)


def comparable(raw: bytes, profile: Path, prompt: str, seen: RequestIds) -> str:
    """Compare complete requests after normalizing only the declared intervention."""
    settings, items = native_request(raw, profile, seen)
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
def guarded_inventory(
    context: TrialContext, parent: Path, frozen: Inventory, *, package_sha256: str | None = None
) -> Iterator[None]:
    """Keep the disposable roots under observation across both native reloads."""
    roots = skill_roots(context)
    profile = context.home / "profile"
    locations = {profile: "global", context.workspace: "project"}
    with unchanged_trees(tuple(locations), recursive=False) as parents, unchanged_trees(roots) as readers:
        # Watch names before checking absence. Removal cannot erase a latched change.
        for directory, scope in locations.items():
            for name in INSTRUCTION_FILES:
                if directory == context.workspace and name == "AGENTS.md" and package_sha256 is not None:
                    # Keep the verified package instruction file open through the last discovery.
                    raw = parents[1].read_file(name, max_bytes=1024 * 1024)
                    if hashlib.sha256(raw).hexdigest() != package_sha256:
                        raise InventoryChanged("Package instructions differ from the installed manifest")
                    continue
                try:
                    (directory / name).lstat()
                except FileNotFoundError:
                    continue
                raise InventoryChanged(f"Anonymous fixture contains {scope} instructions")
        held = pin_fixture_resources(readers)
        current = discover(context, parent, frozen.names)
        frozen.require_disabled(current)
        if any((item.root, item.path) not in held for item in current.owned):
            raise InventoryChanged("Discovered a skill outside the held fixture files")
        yield
        frozen.require_disabled(discover(context, parent, frozen.names))


def capture_prompt(
    context: TrialContext, output: Path, names: tuple[str, ...], prompt: str, *, enable_project_docs: bool = False
) -> bytes:
    """Capture a single anonymous client request at the local scripted endpoint."""
    if context.signin is not None:
        raise ValueError("Skill qualification requires an anonymous profile")
    with prompt_peer(MODEL) as peer:
        call = command(context, MODEL, REASONING_EFFORT, provider={"authentication": "none", "base_url": peer.endpoint})
        if enable_project_docs:
            # Positive control only. Keep the trial permission profile and every other option fixed.
            call[call.index("project_doc_max_bytes=0")] = "project_doc_max_bytes=65536"
        position = call.index("exec")
        call[position:position] = skill_control_options(context, names)
        call[-1] = prompt
        check_invocation(call)
        process = capture(context, call, output, skill_discovery=True)
    verify_active_process_limit_observation(process)
    if process["active_process_limit_observation"]["notification_observed"]:
        raise SkillLoadError("Skill capture reached the active process limit")
    if process["active_process_limit_observation"]["error"] is not None:
        raise SkillLoadError("Skill capture process monitoring failed")
    if process.get("active_process_limit") != SKILL_CAPTURE_PROCESS_LIMIT:
        raise SkillLoadError("Unexpected skill capture process limit")
    if not exited_cleanly(process) or peer.rejected or not peer.request:
        raise ValueError("Native prompt capture failed")
    # A client may exit successfully after dropping skills during discovery.
    if b"failed to load skill " in (output / "stderr.native").read_bytes().lower():
        raise SkillLoadError("Client reported a skill load failure during prompt capture")
    return peer.request


def verify_activation(
    raw: bytes, profile: Path, files: tuple[Path, ...], seen: RequestIds, *, replacement: bool
) -> None:
    """Require the exact prompt followed by one complete native message per fixture."""
    _, items = native_request(raw, profile, seen)
    expected = []
    markers = (MARKERS[3] if replacement else MARKERS[0], MARKERS[1], LAYER_MARKER)
    for name, file, marker in zip((USER, PROJECT, PROJECT_LAYER), files, markers, strict=True):
        text = (
            f"<skill>\n<name>{name}</name>\n<path>{file}</path>\n"
            f"---\nname: {name}\ndescription: {fixture_description(name)}\n---\n\n{marker}\n\n</skill>"
        )
        expected.append({"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]})
    prompt = {"type": "message", "role": "user", "content": [{"type": "input_text", "text": PROMPT}]}
    prefix = items[: -len(expected)]
    if not prefix or prefix[-1] != prompt or prefix.count(prompt) != 1:
        raise ValueError("Missing or repeated activation prompt")
    prior = json.dumps(prefix)
    if any(marker in prior for marker in (*MARKERS, LAYER_MARKER)):
        raise ValueError("Fixture content appeared before activation")
    # Discovery order can vary. Each distinct expected message must occupy one slot.
    if not all(message in items[-len(expected) :] for message in expected):
        raise ValueError("Unexpected skill activation messages")


def request(context: TrialContext, output: Path, frozen: Inventory, prompt: str, seen: RequestIds) -> str:
    """Withhold the captured request on either inventory or directory drift."""
    profile = context.home / "profile"
    with guarded_inventory(context, output.parent, frozen):
        raw = capture_prompt(context, output, frozen.names, prompt)
    return comparable(raw, profile, prompt, seen)


def put_skill(root: Path, name: str, marker: str) -> Path:
    """Install a synthetic skill only in a newly created control directory."""
    folder = root / name
    folder.mkdir(parents=True)
    file = folder / "SKILL.md"
    file.write_bytes(f"---\nname: {name}\ndescription: {fixture_description(name)}\n---\n\n{marker}\n".encode())
    return file


def exercise_transient(context: TrialContext, parent: Path, frozen: Inventory, baseline: str, seen: RequestIds) -> int:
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
                if comparable(raw, context.home / "profile", PROMPT, seen) != baseline:
                    raise ValueError("The transient control changed the request itself")
        except InstructionDirectoryChanged as error:
            if error.directory != root:
                raise
            continue
        raise ValueError("A transient skill escaped detection")
    return len(roots)


def exercise_instructions(
    context: TrialContext,
    parent: Path,
    frozen: Inventory,
    seen: RequestIds,
    mode: Literal["global", "project", "suppressed"],
    baseline: str,
) -> list[str]:
    """Require both the expected request content and the matching directory signal."""
    profile = context.home / "profile"
    root = profile if mode == "global" else context.workspace
    rejected = []
    for name in INSTRUCTION_FILES:
        marker = f"INVENTORY_TEMPORARY_{mode}_{name}_f27c"
        path = root / name
        verified = False
        try:
            with guarded_inventory(context, parent, frozen):
                with path.open("x", encoding="utf-8") as file:
                    file.write(marker + "\n")
                try:
                    raw = capture_prompt(
                        context,
                        parent / f"temporary-{mode}-{name}",
                        frozen.names,
                        PROMPT,
                        enable_project_docs=mode == "project",
                    )
                finally:
                    path.unlink()
                actual = comparable(raw, profile, PROMPT, seen)
                if mode == "suppressed":
                    if actual != baseline or marker in actual:
                        raise ValueError("A suppressed project instruction changed the request")
                elif marker not in actual:
                    raise ValueError(f"The temporary {mode} instruction did not activate")
                verified = True
        except InstructionDirectoryChanged as error:
            if not verified or error.directory != root:
                raise
            rejected.append(name)
        else:
            raise ValueError(f"A temporary {mode} instruction escaped detection")
    return rejected


def install_fixtures(context: TrialContext, scratch: Path, original: Inventory) -> tuple[Inventory, tuple[Path, ...]]:
    """Prove that a fresh listing can distinguish all three disposable skill locations."""
    files = (
        put_skill(context.home / "profile/skills", USER, MARKERS[0]),
        put_skill(context.workspace / ".agents/skills", PROJECT, MARKERS[1]),
        put_skill(context.workspace / ".codex/skills", PROJECT_LAYER, LAYER_MARKER),
    )
    frozen = discover(context, scratch)
    original.require_fixtures(frozen, FIXTURES)
    frozen.require_descriptions({item: fixture_description(item.name) for item in FIXTURES})
    return frozen, files


def restore_inventory(context: TrialContext, scratch: Path, original: Inventory, files: tuple[Path, ...]) -> None:
    """Remove only owned guides and require the unmodified discovery state back."""
    for file in files:
        file.unlink()
        file.parent.rmdir()
    if discover(context, scratch) != original:
        raise InventoryChanged("Skill discovery did not return to the original inventory")


def restore_baseline(
    context: TrialContext, scratch: Path, original: Inventory, files: tuple[Path, ...], baseline: str, seen: RequestIds
) -> None:
    """Detect residual instructions even when native discovery has returned to its original state."""
    restore_inventory(context, scratch, original, files)
    if request(context, scratch / "restored", original, PROMPT, seen) != baseline:
        raise InventoryChanged("Removing the temporary guides did not restore the baseline request")


def check_discovery(context: TrialContext, scratch: Path, original: Inventory) -> dict[str, Any]:
    """Require the original inventory to be empty and reproducible without issuing a prompt."""
    frozen, files = install_fixtures(context, scratch, original)
    restore_inventory(context, scratch, original, files)
    return {
        "mode": "discovery",
        "ok": not original.outside,
        "observed_fixture_entrypoints": len(frozen.owned),
        "prompt_requests": 0,
    }


def exercise_requests(context: TrialContext, scratch: Path, original: Inventory) -> dict[str, Any]:
    """Compare anonymous requests with and without synthetic instructions."""
    profile = context.home / "profile/skills"
    # The first exec initializes client state in the disposable profile.
    # Compare its complete normalized request to a fully guarded replay.
    disabled = discover(context, scratch, original.names)
    original.require_disabled(disabled)
    seen: RequestIds = set()
    startup = capture_prompt(context, scratch / "startup", original.names, PROMPT)
    first = comparable(startup, context.home / "profile", PROMPT, seen)
    empty = request(context, scratch / "empty", original, PROMPT, seen)
    if first != empty:
        raise ValueError("The initial client request differs from the guarded replay")
    frozen, files = install_fixtures(context, scratch, original)
    user = files[0]
    positive = capture_prompt(context, scratch / "positive", (), PROMPT)
    verify_activation(positive, context.home / "profile", files, seen, replacement=False)
    baseline = request(context, scratch / "baseline", frozen, PROMPT, seen)
    intervention = request(context, scratch / "intervention", frozen, PROMPT + SUFFIX, seen)
    if baseline != empty or any(marker in baseline for marker in (*MARKERS, LAYER_MARKER)):
        raise ValueError("A disabled skill contaminated the comparison")
    if intervention != baseline:
        raise ValueError("Matched prompts differ outside the intervention")
    transient = exercise_transient(context, scratch, frozen, baseline, seen)
    globals_rejected = exercise_instructions(context, scratch, frozen, seen, "global", baseline)
    project_rejected = exercise_instructions(context, scratch, frozen, seen, "project", baseline)
    suppressed_rejected = exercise_instructions(context, scratch, frozen, seen, "suppressed", baseline)
    # A body edit need not change skills/list metadata. Test actual suppression.
    user.write_bytes(user.read_bytes().replace(MARKERS[0].encode(), MARKERS[3].encode()))
    replaced = capture_prompt(context, scratch / "replacement-positive", (), PROMPT)
    verify_activation(replaced, context.home / "profile", files, seen, replacement=True)
    if request(context, scratch / "replacement", frozen, PROMPT, seen) != baseline:
        raise ValueError("A replacement changed the baseline")
    user.parent.rename(profile / "moved")
    for label in ("relocated", "added"):
        if label == "added":
            (profile / "moved").rename(user.parent)
            files = (*files, put_skill(profile, LATE, MARKERS[2]))
        destination = scratch / label
        try:
            request(context, destination, frozen, PROMPT, seen)
        except InventoryChanged:
            if destination.exists():
                raise ValueError("Drift detected only after prompt launch") from None
        else:
            raise ValueError("Changed inventory was accepted")
    expected = FIXTURES | {LATE_FIXTURE}
    updated = discover(context, scratch)
    original.require_fixtures(updated, expected)
    updated.require_descriptions({item: fixture_description(item.name) for item in expected})
    if request(context, scratch / "refrozen", updated, PROMPT, seen) != baseline:
        raise ValueError("Updated inventory did not restore the baseline")
    restore_baseline(context, scratch, original, files, baseline, seen)
    return {
        "mode": "requests",
        "ok": True,
        "initial_names": len(frozen.names),
        "updated_names": len(updated.names),
        "outside_enabled_with_controls": len(disabled.outside_enabled),
        "protected_fixture_entrypoints": len(frozen.owned),
        "drift_rejected_before_launch": ["relocated", "added"],
        "transient_changes_rejected": transient,
        "global_changes_rejected": globals_rejected,
        "project_changes_rejected": project_rejected,
        "suppressed_project_changes_rejected": suppressed_rejected,
        "distinct_sessions": sum(key == "session_id" for key, _ in seen),
        "matched_requests": ["startup", "empty", "baseline", "intervention", "replacement", "refrozen", "restored"],
    }


def qualify(qualification: Path, *, discovery_only: bool = False, require_empty: bool | None = None) -> dict[str, Any]:
    """Run positive, paired, transient, replacement and inventory drift controls.

    Parameters
    ----------
    qualification : Path
        Current local model-free context qualification.
    discovery_only : bool
        Require empty native discovery without making any prompt requests.
    require_empty : bool or None
        Default to empty discovery before requests. Explicit False permits a suppression diagnostic.

    Returns
    -------
    dict
        Aggregate observations with no local skills, paths or model scores.
    """
    if require_empty is None:
        require_empty = not discovery_only
    if discovery_only and require_empty:
        raise ValueError("Select either discovery alone or discovery followed by request controls")
    record = qualification / "qualification.json"
    initial = digest(record)
    controller = digest(Path(__file__))
    admission = strict_json(record.read_text(encoding="utf-8"))
    if not check(qualification)["ok"]:
        if admission.get("source_sha256") != sources():
            raise ContextSourcesChanged("Recapture the anonymous context with the current tools")
        raise ValueError("Native context qualification did not pass")
    cli, python, git = (Path(admission[key]).resolve(strict=True) for key in ("cli", "python", "git"))
    report = _run_inventory(cli, python, git, discovery_only=discovery_only, require_empty=require_empty)
    if digest(record) != initial or digest(Path(__file__)) != controller or not check(qualification)["ok"]:
        raise ValueError("Runtime evidence changed")
    return {
        **report,
        "cli_sha256": admission["cli_sha256"],
        "context_sha256": initial,
        "controller_sha256": controller,
    }


def _run_inventory(cli: Path, python: Path, git: Path, *, discovery_only: bool, require_empty: bool) -> dict[str, Any]:
    """Run the same private discovery transaction before and after context qualification."""
    with tempfile.TemporaryDirectory(prefix="skill-inventory-") as raw:
        scratch = Path(raw).resolve(strict=True)
        workspace = scratch / "Fixture Ω"
        workspace.mkdir()
        initialize_fixture(git, workspace, scratch / "git")
        context = create_context(
            scratch / "ctrl", workspace, cli, python, tuple(dict.fromkeys((cli.parent, python.parent)))
        )
        (context.home / "sqlite").mkdir()
        for root in skill_roots(context):
            root.mkdir(exist_ok=True)
            if root.name in {".agents", ".codex"}:
                (root / "skills").mkdir(exist_ok=True)
        original = discover(context, scratch)
        if original.owned or set(original.names).intersection({USER, PROJECT, PROJECT_LAYER, LATE, TRANSIENT}):
            raise ValueError("Fixture names collide with an existing skill")
        if discovery_only or require_empty:
            report = check_discovery(context, scratch, original)
            if require_empty and report["ok"]:
                report = {
                    "observed_fixture_entrypoints": report["observed_fixture_entrypoints"],
                    **exercise_requests(context, scratch, original),
                }
        else:
            report = exercise_requests(context, scratch, original)
        report["empty_discovery_required"] = discovery_only or require_empty
    if scratch.exists():
        raise ValueError("Inventory fixture cleanup failed")
    return {
        **report,
        "initial_discovery_empty": not original.outside,
        "model_inferences": 0,
        "complete_trial_boundary_qualified": False,
        "discovered_outside_watched_trees": len(original.outside),
        "outside_by_scope": original.outside_counts(),
        "outside_enabled_before_controls": len(original.outside_enabled),
    }


def _pinned_cli_digest() -> str:
    pin = strict_json((Path(__file__).resolve().parents[1] / "toolchains/bootstrap/codex.json").read_bytes())
    return pin["files"][pin["executable"]]["sha256"]


def _preflight(cli: Path, python: Path, git: Path) -> dict[str, Any]:
    """Reject contaminated workers before running any prompt or command controls."""
    inputs = (cli, python, git, Path(__file__))
    if any(not item.is_absolute() or not item.is_file() for item in inputs):
        raise ValueError("Preflight requires absolute runtime file paths")
    identities = tuple(map(digest, inputs))
    if identities[0] != _pinned_cli_digest():
        raise ValueError("Unexpected preflight client")
    report = _run_inventory(cli, python, git, discovery_only=True, require_empty=False)
    if tuple(map(digest, inputs)) != identities:
        raise ValueError("Preflight runtime changed")
    return {**report, "mode": "preflight", "cli_sha256": identities[0], "controller_sha256": identities[-1]}


def signin_home_observations(home: Path) -> list[str]:
    """Report only metadata from the nominated profile. Never use it to run the client."""
    identity = home_identity(str(home))
    if not home.is_absolute() or ".." in identity.parts or not identity.name or not checked_path(home).is_dir():
        raise ValueError("Expected an absolute local profile directory")
    return list(profile_context_issues(home))


def build_parser() -> argparse.ArgumentParser:
    """Declare the required private qualification.

    Returns
    -------
    argparse.ArgumentParser
        Parser for this local control.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--qualification", type=Path)
    source.add_argument(
        "--preflight",
        type=Path,
        nargs=3,
        metavar=("CLI", "PYTHON", "GIT"),
        help="Screen a worker with absolute executable paths and no prompts. Cannot qualify a baseline.",
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--check-discovery",
        action="store_true",
        help="Require empty discovery without sending a prompt. Exit 3 for outside skills.",
    )
    modes.add_argument(
        "--require-empty",
        action="store_true",
        help="Run request controls only after empty discovery (default). Exit 3 for outside skills.",
    )
    modes.add_argument(
        "--diagnose-suppression",
        action="store_true",
        help="Test suppression with outside skills present. This cannot qualify a baseline.",
    )
    parser.add_argument(
        "--signin-home",
        type=Path,
        help="With --check-discovery, also check a sign-in directory for unrelated context without reading files.",
    )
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
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.preflight and (args.signin_home or args.require_empty or args.check_discovery or args.diagnose_suppression):
        parser.error("--preflight cannot be combined with qualification or profile checks")
    if args.signin_home and not args.check_discovery:
        parser.error("--signin-home requires --check-discovery")
    try:
        before = signin_home_observations(args.signin_home) if args.signin_home else None
        if args.preflight:
            report = _preflight(*args.preflight)
        else:
            report = qualify(
                args.qualification.resolve(strict=True),
                discovery_only=args.check_discovery,
                require_empty=not (args.check_discovery or args.diagnose_suppression),
            )
        if before is not None:
            if signin_home_observations(args.signin_home) != before:
                raise InventoryChanged("Profile observations changed during discovery")
            report["signin_home_observations"] = before
            report["ok"] = report["ok"] and not before
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError) as error:
        report = {
            "ok": False,
            "error": type(error).__name__,
            "model_inferences": 0,
            "complete_trial_boundary_qualified": False,
        }
    if report["ok"]:
        message = "Discovery empty" if args.check_discovery else "Skill inventory controls passed"
        if args.preflight:
            message = "Preflight empty. Full context and request checks remain required."
        if args.diagnose_suppression:
            message = "Suppression diagnostic passed. Baseline eligibility remains unverified."
        status = 0
    elif report.get("signin_home_observations"):
        message = "Sign-in profile needs review. " + ", ".join(report["signin_home_observations"])
        if not report["initial_discovery_empty"]:
            message += ". Outside skills discovered"
        status = 3
    elif report.get("initial_discovery_empty") is False:
        message = "Outside skills discovered. Repeat on a dedicated worker with a clean profile."
        status = 3
    else:
        message = "Skill inventory controls failed"
        if report.get("error") == "ContextSourcesChanged":
            message += ". Recapture the anonymous context with the current tools"
        status = 1
    print(json.dumps(report, indent=2) if args.json else message)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
