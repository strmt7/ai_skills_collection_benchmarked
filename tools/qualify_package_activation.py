"""Verify explicit skill activation in an installed ZIP with a scripted response and no model inference."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import package_skills
import qualify_skill_inventory as inventory
import qualify_trial_context as native
from _lib_b.frontmatter_utils import parse
from _trial_context import TrialContext, create_context, temporary_trial_paths
from _trial_transcript import strict_json


class ActivationError(ValueError):
    """A fixed diagnostic safe to report without private request details."""


class MessageDifference(ActivationError):
    """Describe a failed comparison with counts and a public entrypoint digest only."""

    def __init__(
        self,
        error: str,
        expected_digest: str,
        negative: list[dict[str, Any]],
        positive: list[dict[str, Any]],
        addition: dict[str, Any],
    ) -> None:
        super().__init__(error)
        self.observation = {
            "entry_sha256": expected_digest,
            "disabled_messages": len(negative),
            "enabled_messages": len(positive),
            "original_prefix_preserved": native.same_json(positive[: len(negative)], negative),
            "exact_wrapper_messages": sum(native.same_json(item, addition) for item in positive),
        }


class CaptureFailure(ActivationError):
    """Report input identities only after cleanup and closing checks."""

    def __init__(self, error: Exception) -> None:
        super().__init__(str(error) if isinstance(error, ActivationError) else type(error).__name__)
        self.verified_inputs: dict[str, Any] | None = None


class StartupFailure(CaptureFailure):
    """Discovery succeeded, but the disabled baseline was not established."""

    def __init__(self, error: Exception, phase: str, installed: int) -> None:
        super().__init__(error)
        self.details = {"phase": phase, "installed_entrypoints": installed}


class PairFailure(CaptureFailure):
    """Identify a failed comparison without exposing a prompt or a private path."""

    def __init__(self, error: Exception, index: int, selected: int, positive_first: bool) -> None:
        super().__init__(error)
        self.observation = error.observation if isinstance(error, MessageDifference) else None
        self.details = {"position": index + 1, "selected": selected, "positive_first": positive_first}


def _sources() -> dict[str, str]:
    return {
        path.name: native.digest(path) for path in map(Path, (__file__, inventory.__file__, package_skills.__file__))
    }


Request = tuple[str, list[dict[str, Any]]]


def _request(context: TrialContext, disabled: tuple[str, ...], prompt: str, seen: native.RequestIds) -> Request:
    with tempfile.TemporaryDirectory(dir=context.home.parent) as tmp:
        try:
            raw = inventory.capture_prompt(context, Path(tmp) / "capture", disabled, prompt)
        except inventory.SkillLoadError as error:
            raise ActivationError(str(error)) from error
    body = strict_json(raw.decode())
    if not isinstance(body, dict) or not isinstance(body.get("input"), list) or not body["input"]:
        raise ActivationError("Missing request input")
    if not all(isinstance(item, dict) for item in body["input"]):
        raise ActivationError("Invalid input message")
    settings = native.comparable_settings(body, seen)
    return settings, native.semantic_messages(body["input"], context.home / "profile")


def _baseline(request: Request, prompt: str) -> Request:
    """Compare the whole disabled request, excluding only the verified prompt content."""
    settings, messages = request
    last = messages[-1]
    if last.get("role") != "user" or last.get("content") != [{"type": "input_text", "text": prompt}]:
        raise ActivationError("Expected the requested prompt without activation")
    if "<skill>" in json.dumps(messages, ensure_ascii=False):
        raise ActivationError("Unexpected skill in disabled request")
    envelope = {key: value for key, value in last.items() if key != "content"}
    return settings, [*messages[:-1], envelope]


def _date_change(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> bool:
    """Identify a single changed environment date for diagnostics only."""
    if len(before) != len(after):
        return False
    changes = [(a, b) for a, b in zip(before, after, strict=True) if not native.same_json(a, b)]
    if len(changes) != 1:
        return False
    dates = []
    stripped = []
    for row in changes[0]:
        match row:
            case {"type": "message", "role": "user", "content": [{"type": "input_text", "text": str(text)} as part]}:
                pass
            case _:
                return False
        if not text.startswith("<environment_context>\n") or not text.endswith("\n</environment_context>"):
            return False
        matches = re.findall(r"^ +<current_date>([0-9]{4}-[0-9]{2}-[0-9]{2})</current_date>$", text, re.MULTILINE)
        if len(matches) != 1:
            return False
        try:
            dates.append(date.fromisoformat(matches[0]))
        except ValueError:
            return False
        tagged = f"<current_date>{matches[0]}</current_date>"
        if text.count(tagged) != 1:
            return False
        stripped.append({**row, "content": [{**part, "text": text.replace(tagged, "<current_date/>")}]})
    return dates[0] != dates[1] and native.same_json(*stripped)


def _require_baseline(observed: Request, baseline: Request, message: str) -> None:
    if observed[0] != baseline[0]:
        raise ActivationError(message + " (request settings changed)")
    if not native.same_json(observed[1], baseline[1]):
        if _date_change(baseline[1], observed[1]):
            raise ActivationError(message + " (environment date changed)")
        raise ActivationError(message + " (message content or structure changed)")


def _activation_prompt(entry: Path, linked: bool) -> str:
    """Keep the request identical across conditions except for the chosen mention form."""
    mention = f"${entry.parent.name}"
    if linked:
        path = str(entry)
        if not entry.is_absolute() or ")" in path or not path.isprintable():
            raise ActivationError("Installed path cannot be represented in a linked mention")
        mention = f"[{mention}]({path})"
    return f"Use {mention} to review the request. Do not edit."


def _check_pair(
    context: TrialContext,
    frozen: inventory.Inventory,
    entry: Path,
    expected_digest: str,
    positive_first: bool,
    seen: native.RequestIds,
    baseline: Request,
    linked: bool = False,
) -> dict[str, Any]:
    name = entry.parent.name
    raw = entry.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_digest:
        raise ActivationError("Installed entrypoint changed")
    prompt = _activation_prompt(entry, linked)
    enabled = tuple(n for n in frozen.names if n != name)
    active = inventory.discover(context, context.home.parent, enabled)
    expected = inventory.Fixture(2, f"skills/{name}/SKILL.md", name, "repo")
    if (
        active.fingerprint != frozen.fingerprint
        or active.enabled != 1
        or active.outside_enabled
        or active.owned_enabled != {expected}
    ):
        raise ActivationError("Expected only the requested installed skill to be active")
    pair = {}
    for positive in (positive_first, not positive_first):
        pair[positive] = _request(context, enabled if positive else frozen.names, prompt, seen)
    before, negative = pair[False]
    after, positive_items = pair[True]
    if before != after:
        raise ActivationError("Request settings changed")
    _require_baseline(_baseline(pair[False], prompt), baseline, "Disabled request differs from the startup baseline")
    text = f"<skill>\n<name>{name}</name>\n<path>{entry}</path>\n{raw.decode('utf-8')}\n</skill>"
    addition = {"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}
    if len(positive_items) != len(negative) + 1:
        reason = "Unexpected activated message count"
    elif not native.same_json(positive_items[:-1], negative):
        if _date_change(negative, positive_items[:-1]):
            raise ActivationError("Environment date changed within the request pair")
        reason = "Activation changed the original message prefix"
    elif not native.same_json(positive_items[-1], addition):
        reason = "Activated wrapper differs from the installed entrypoint"
    else:
        reason = None
    if reason:
        raise MessageDifference(reason, expected_digest, negative, positive_items, addition)
    return {"name": name, "sha256": expected_digest, "bytes": len(raw), "positive_first": positive_first}


class _DiscoverySeries:
    """Keep only the outside inventory digests in memory across fresh installations."""

    def __init__(self) -> None:
        self.outside: tuple[tuple[str, str], ...] | None = None
        self.enabled: frozenset[str] = frozenset()

    def observe(self, snapshot: inventory.Inventory) -> None:
        if self.outside is None:
            self.outside = snapshot.outside
            self.enabled = snapshot.outside_enabled
        elif self.outside != snapshot.outside or self.enabled != snapshot.outside_enabled:
            raise ActivationError("Outside skill inventory changed")


def _discover_installed(
    context: TrialContext,
    entries: list[Path],
    manifest: dict[str, Any],
    series: _DiscoverySeries | None,
) -> inventory.Inventory:
    """Check all installed routing metadata before capturing a request."""
    workspace = context.workspace
    scratch = context.home.parent
    descriptions = {}
    for entry in entries:
        raw = entry.read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest["files"][entry.relative_to(workspace).as_posix()]["sha256"]:
            raise ActivationError("Installed entrypoint changed")
        metadata, _ = parse(raw.decode("utf-8"))
        alias = entry.parent.name
        description = metadata.get("description")
        if metadata.get("name") != alias or not isinstance(description, str) or not description.strip():
            raise ActivationError("Invalid installed routing metadata")
        descriptions[inventory.Fixture(2, f"skills/{alias}/SKILL.md", alias, "repo")] = description
    frozen = inventory.discover(context, scratch)
    if series is not None:
        series.observe(frozen)
    if set(frozen.owned) != descriptions.keys() or frozen.enabled != len(descriptions) + len(frozen.outside_enabled):
        raise ActivationError("Installed discovery differs from the package")
    frozen.require_descriptions(descriptions)
    frozen.require_disabled(inventory.discover(context, scratch, frozen.names))
    return frozen


def _exercise(
    context: TrialContext,
    package: dict[str, Any],
    name: str | None,
    series: _DiscoverySeries | None = None,
    enabled_first: bool = False,
    linked: bool = False,
) -> dict[str, Any]:
    workspace = context.workspace
    scratch = context.home.parent
    (context.home / "sqlite").mkdir()
    for root in inventory.skill_roots(context):
        root.mkdir(exist_ok=True)
        if root.name in {".agents", ".codex"}:
            (root / "skills").mkdir(exist_ok=True)

    manifest = strict_json((workspace / package_skills.MANIFEST).read_bytes())
    instructions = manifest["files"]["AGENTS.md"]["sha256"]
    if not isinstance(instructions, str):
        raise ActivationError("Missing package instruction digest")
    entries = sorted((workspace / ".agents/skills").glob("*/SKILL.md"))
    names = {path.parent.name for path in entries}
    subjects = [path for path in entries if path.parent.name not in package_skills.TOOL_SKILLS]
    expected = 1 if package.get("library") else package["skills"]
    if not subjects or len(subjects) != expected or not names.issuperset(package_skills.TOOL_SKILLS):
        raise ActivationError("Package entrypoint count differs")
    selected = [path for path in subjects if name is None or path.parent.name == name]
    if not selected:
        raise ActivationError("Unknown package entrypoint")
    frozen = _discover_installed(context, entries, manifest, series)
    seen: native.RequestIds = set()
    # Initialize the private profile, then check the first request again under observation.
    try:
        startup = _request(context, frozen.names, inventory.PROMPT, seen)
        baseline = _baseline(startup, inventory.PROMPT)
    except (OSError, ValueError, RuntimeError, TypeError, KeyError) as error:
        raise StartupFailure(error, "startup", len(entries)) from error
    mismatch = None
    with inventory.guarded_inventory(context, scratch, frozen, package_sha256=instructions):
        try:
            replay = _request(context, frozen.names, inventory.PROMPT, seen)
            _require_baseline(_baseline(replay, inventory.PROMPT), baseline, "Initial request changed on replay")
        except (OSError, ValueError, RuntimeError, TypeError, KeyError) as error:
            raise StartupFailure(error, "replay", len(entries)) from error
        pairs = []
        for i, path in enumerate(selected):
            expected_digest = manifest["files"][path.relative_to(workspace).as_posix()]["sha256"]
            positive_first = enabled_first != bool(i % 2)
            try:
                pair = _check_pair(context, frozen, path, expected_digest, positive_first, seen, baseline, linked)
            except MessageDifference as error:
                # Exit normally so the guard checks disabled discovery before we restore it.
                mismatch = PairFailure(error, i, len(selected), positive_first)
                break
            except (OSError, ValueError, RuntimeError, TypeError, KeyError) as error:
                raise PairFailure(error, i, len(selected), positive_first) from error
            pairs.append(pair)
    if frozen != inventory.discover(context, scratch):
        raise ActivationError("Discovery changed after comparison")
    if mismatch is not None:
        raise mismatch
    return {
        "discovered_outside_watched_trees": len(frozen.outside),
        "outside_by_scope": frozen.outside_counts(),
        "instructions_sha256": instructions,
        "available_entrypoints": len(subjects),
        "checked_entrypoints": pairs,
        "distinct_sessions": sum(key == "session_id" for key, _ in seen),
    }


def qualify(
    qualification: Path,
    archive: Path,
    name: str | None = None,
    series: _DiscoverySeries | None = None,
    enabled_first: bool = False,
    linked: bool = False,
) -> dict[str, Any]:
    """Compare explicit mentions with the identical request after disabling all listed skills.

    The output records only package identities and aggregate client observations.
    A successful comparison does not establish a clean user profile or model efficacy.
    """
    sources = _sources()
    record = qualification / "qualification.json"
    initial = native.digest(record)
    if not native.check(qualification)["ok"]:
        raise ActivationError("Current context qualification required")
    admission = strict_json(record.read_text(encoding="utf-8"))
    cli, python, git = (Path(admission[key]).resolve(strict=True) for key in ("cli", "python", "git"))
    with temporary_trial_paths() as (workspace, home):
        package = package_skills.extract(archive, workspace)
        native.initialize_fixture(git, workspace, home.parent / "git")
        context = create_context(home, workspace, cli, python, tuple(dict.fromkeys((cli.parent, python.parent))))
        result: dict[str, Any] | CaptureFailure
        try:
            result = _exercise(context, package, name, series, enabled_first, linked)
        except CaptureFailure as error:
            # Always finish cleanup and recheck the inputs before attributing a mismatch.
            result = error
    if (
        workspace.parent.exists()
        or native.digest(archive) != package["sha256"]
        or native.digest(record) != initial
        or _sources() != sources
        or not native.check(qualification)["ok"]
    ):
        raise ActivationError("Cleanup or input identity check failed")
    if isinstance(result, CaptureFailure):
        result.verified_inputs = {
            "archive_sha256": package["sha256"],
            "cli_sha256": admission["cli_sha256"],
            "qualification_sha256": initial,
            "source_sha256": sources,
        }
        raise result
    return {
        "ok": True,
        "scope": "explicit_package_activation",
        "source_sha256": sources,
        "package": package,
        "qualification_sha256": initial,
        "cli_sha256": admission["cli_sha256"],
        "complete_trial_boundary_qualified": False,
        "model_inferences": 0,
        **result,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--qualification", type=Path, required=True, help="Local model-free context qualification")
    parser.add_argument("--archive", type=Path, required=True, help="Skill ZIP to verify and install temporarily")
    parser.add_argument("--name", help="Limit checks to this installed name. The library exposes skill-library.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--compare-archive",
        type=Path,
        help="Compare one maintained entrypoint across two direct packages in four fresh installations.",
    )
    group.add_argument("--repeat", type=int, help="Preselect the number of fresh installations to compare.")
    parser.add_argument(
        "--order",
        choices=("disabled-first", "enabled-first", "crossover"),
        help="Choose the first pair's starting condition. Crossover reverses it on alternate installations.",
    )
    parser.add_argument(
        "--linked",
        action="store_true",
        help="Test an explicit installed file link instead of the default name mention.",
    )
    parser.add_argument("--json", action="store_true")
    return parser


def _attempt(args: argparse.Namespace, enabled_first: bool, series: _DiscoverySeries | None = None) -> dict[str, Any]:
    try:
        return qualify(
            args.qualification.resolve(strict=True),
            args.archive.resolve(strict=True),
            args.name,
            series,
            enabled_first,
            args.linked,
        )
    except (OSError, ValueError, RuntimeError, BadZipFile, TypeError, KeyError) as error:
        report: dict[str, Any] = {
            "ok": False,
            "error": str(error) if isinstance(error, ActivationError) else type(error).__name__,
            "complete_trial_boundary_qualified": False,
        }
        if isinstance(error, CaptureFailure) and error.verified_inputs is not None:
            report["verified_inputs"] = error.verified_inputs
        if isinstance(error, StartupFailure):
            report["failed_startup"] = error.details
        if isinstance(error, PairFailure):
            report["failed_pair"] = error.details
            if error.observation is not None:
                report["activation_observation"] = error.observation
        return report


@dataclass(frozen=True)
class _Package:
    digest: str
    revision: str
    skills: dict[str, dict[str, Any]]
    files: dict[str, dict[str, Any]]


def _package(path: Path) -> _Package:
    with tempfile.TemporaryDirectory() as parent:
        root = Path(parent) / "installation"
        report = package_skills.extract(path, root)
        if report.get("library") or report.get("variant") != "maintained":
            raise ActivationError("Comparison requires two maintained direct packages")
        manifest = strict_json((root / package_skills.MANIFEST).read_bytes())
        skills = {row["entrypoint"].split("/")[2]: row for row in manifest["skills"]}
        return _Package(report["sha256"], report["collection_commit"], skills, manifest["files"])


def _shared_files(package: _Package, changed: set[str]) -> dict[str, dict[str, Any]]:
    # These are the only selection-dependent files in maintained direct packages.
    excluded = tuple(
        prefix + name + "/" for name in changed for prefix in (".agents/skills/", "included/improved/skills/")
    )
    return {
        path: identity
        for path, identity in package.files.items()
        if path != "docs/benchmark-results.md" and not path.startswith(excluded)
    }


def _comparison(archives: tuple[Path, Path], name: str) -> dict[str, str]:
    first, second = map(_package, archives)
    common = first.skills.keys() & second.skills.keys()
    changed = first.skills.keys() ^ second.skills.keys()
    if name not in common or not changed or first.revision != second.revision:
        raise ActivationError("Select the same installed name from different selections at one revision")
    if any(not native.same_json(first.skills[k], second.skills[k]) for k in common) or not native.same_json(
        _shared_files(first, changed), _shared_files(second, changed)
    ):
        raise ActivationError("Shared package inputs differ")
    return {
        "A": first.digest,
        "B": second.digest,
        "entry_sha256": first.files[first.skills[name]["entrypoint"]]["sha256"],
        "collection_commit": first.revision,
    }


def _repeat(args: argparse.Namespace, comparison: dict[str, str] | None = None) -> dict[str, Any]:
    """Keep every result. Stop on infrastructure failure or identity drift."""
    attempts = []
    expected = None
    successes: dict[str, dict[str, Any]] = {}
    stopped = None
    series = _DiscoverySeries()
    for index in range(args.repeat):
        enabled_first = args.order == "enabled-first" or (args.order == "crossover" and index % 2 == 1)
        arm = "ABBA"[index] if comparison else "A"
        selected = args if arm == "A" else argparse.Namespace(**{**vars(args), "archive": args.compare_archive})
        if comparison and not _matches_archive(selected.archive, comparison[arm]):
            stopped = "Archive changed before scheduled installation"
            break
        trial = _attempt(selected, enabled_first, series)
        attempts.append(trial)
        if trial["ok"]:
            inputs = {
                "archive_sha256": trial["package"]["sha256"],
                "cli_sha256": trial["cli_sha256"],
                "qualification_sha256": trial["qualification_sha256"],
                "source_sha256": trial["source_sha256"],
            }
        elif "activation_observation" in trial and "verified_inputs" in trial:
            inputs = trial["verified_inputs"]
        else:
            stopped = "Control failed before a verified message comparison"
            break
        if comparison:
            if trial["ok"]:
                [pair] = trial["checked_entrypoints"]
                digest = pair["sha256"]
            else:
                digest = trial["activation_observation"]["entry_sha256"]
            if inputs["archive_sha256"] != comparison[arm] or digest != comparison["entry_sha256"]:
                stopped = "Scheduled archive or entrypoint changed"
                break
            inputs = {k: v for k, v in inputs.items() if k != "archive_sha256"}
        if expected is not None and not native.same_json(inputs, expected):
            stopped = "Inputs changed between installations"
            break
        expected = inputs
        if trial["ok"]:
            pairs = trial["checked_entrypoints"]
            if not pairs or any(
                pair["positive_first"] is not (enabled_first != bool(i % 2)) for i, pair in enumerate(pairs)
            ):
                stopped = "Observed pair order differs from the schedule"
                break
            # Only the predeclared order may vary. Preserve the original rows in attempts.
            observation = {
                **trial,
                "checked_entrypoints": [
                    {key: value for key, value in pair.items() if key != "positive_first"} for pair in pairs
                ],
            }
            if arm in successes and not native.same_json(observation, successes[arm]):
                stopped = "Successful observations differ between installations"
                break
            successes[arm] = observation
    passed = sum(trial["ok"] is True for trial in attempts)
    return {
        "scope": "repeated_explicit_package_activation",
        "ok": stopped is None and passed == args.repeat,
        "requested": args.repeat,
        "order": args.order,
        "passed": passed,
        "stopped": stopped,
        "attempts": attempts,
        "complete_trial_boundary_qualified": False,
        "model_inferences": 0,
    }


def _matches_archive(path: Path, expected: str) -> bool:
    try:
        return native.digest(path) == expected
    except OSError:
        return False


def _compare(args: argparse.Namespace) -> dict[str, Any]:
    archives = (args.archive, args.compare_archive)
    try:
        comparison = _comparison(archives, args.name)
    except (OSError, ValueError, RuntimeError, BadZipFile, TypeError, KeyError) as error:
        return {
            "ok": False,
            "error": str(error) if isinstance(error, ActivationError) else type(error).__name__,
            "complete_trial_boundary_qualified": False,
            "model_inferences": 0,
        }
    args.repeat, args.order = 4, "crossover"
    result = _repeat(args, comparison)
    result.update(scope="matched_package_activation", comparison=comparison, schedule=list("ABBA"))
    unchanged = all(_matches_archive(path, comparison[key]) for key, path in zip("AB", archives, strict=True))
    if not unchanged:
        result.update(ok=False, stopped=result["stopped"] or "Archive changed before comparison closed")
    return result


def main(argv: list[str] | None = None) -> int:
    """Check explicit package activation without publishing paths or client messages."""
    parser = build_parser()
    args = parser.parse_args(argv)
    # Older argparse releases can treat an explicit group value equal to its default as absent.
    if args.repeat is None:
        args.repeat = 1
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    if args.order == "crossover" and args.repeat % 2:
        parser.error("--order crossover requires an even --repeat count")
    if args.compare_archive is not None:
        if not args.name or args.order is not None:
            parser.error("--compare-archive requires --name and sets its own request order")
        report = _compare(args)
    else:
        args.order = args.order or "disabled-first"
        report = _attempt(args, args.order == "enabled-first") if args.repeat == 1 else _repeat(args)
    report["mention"] = "linked" if args.linked else "name"
    if args.json:
        print(json.dumps(report, indent=2))
    elif "attempts" in report:
        status = report["stopped"] or ("All checks passed" if report["ok"] else "Activation differed")
        print(f"{status}. Passed {report['passed']} of {report['requested']} requested checks. No model run.")
    elif report["ok"]:
        count = len(report["checked_entrypoints"])
        print(
            f"Verified explicit activation for {count} of {report['available_entrypoints']} entrypoints. "
            f"Observed {report['discovered_outside_watched_trees']} outside skills. No model run."
        )
    else:
        pair = report.get("failed_pair")
        location = f" at pair {pair['position']} of {pair['selected']}" if pair else ""
        if startup := report.get("failed_startup"):
            location = f" during {startup['phase']} with {startup['installed_entrypoints']} installed entrypoints"
        print(f"Package activation check failed{location} ({report['error']})")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
