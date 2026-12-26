"""Compare first-request message sizes in verified direct and library worker captures."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import _worker_request_check as controls
import package_skills
import qualify_trial_context as native
import qualify_worker_discovery as discovery
from _trial_transcript import strict_json


class ComparisonError(ValueError):
    """Fixed diagnostic safe to include in a portable comparison report."""


def _inputs(
    directory: Path, digest: str, seen: native.RequestIds, *, clean: bool
) -> tuple[str, dict[str, list[dict[str, Any]]]]:
    """Read the exact replayed transcript. Preserve message text and remove only item IDs."""
    paths = list((directory / "client").glob("*-requests.stdout.native"))
    if len(paths) != 1:
        raise ComparisonError("Expected one request transcript per worker")
    with paths[0].open("rb") as stream:
        raw = stream.read(2 * discovery.MIB + 1)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ComparisonError("Request transcript changed after replay")
    phases = controls.PHASES[:3] if clean else controls.PHASES
    result = {}
    settings = set()
    for phase, line in zip(phases, raw.splitlines(), strict=True):
        request = strict_json(strict_json(line)["raw"])
        settings.add(native.comparable_settings(request, seen))
        items = request["input"]
        result[phase] = [{k: v for k, v in item.items() if k != "id"} for item in items]
    if len(settings) != 1:
        raise ComparisonError("Worker settings changed")
    installation, _ = controls.independent_settings(settings.pop())
    return installation, result


def _sizes(messages: dict[str, list[dict[str, Any]]]) -> dict[str, int]:
    """Count UTF-8 bytes of message text only, excluding tool definitions and envelopes."""
    return {
        phase: sum(
            len(part["text"].encode()) for item in items if item["type"] == "message" for part in item["content"]
        )
        for phase, items in messages.items()
    }


def _activation(messages: dict[str, list[dict[str, Any]]]) -> bytes:
    """Isolate only the extra message sent when the named entrypoint is enabled."""
    active = messages["active"]
    if not active or active[:-1] != messages["installed"]:
        raise ComparisonError("Explicit activation did not append exactly one message")
    item = active[-1]
    if item["type"] != "message" or item["role"] != "user" or len(item["content"]) != 1:
        raise ComparisonError("Expected one explicit skill message")
    return item["content"][0]["text"].encode()


def _archive_identity(
    archive: Path, package: Path, report: dict[str, Any], *, library: bool, inline: bool
) -> tuple[str, tuple[str, ...], bool]:
    """Bind the replayed installation to a rebuild from the published commit."""
    verified = package_skills.verify(archive, rebuild_from=discovery.ROOT)
    if not verified.pop("manifest_reproduced", False) or not native.same_json(verified, report["package"]):
        raise ComparisonError("Archive differs from the verified worker package")
    if (
        verified.get("variant") != "maintained"
        or verified.get("library", False) != library
        or verified.get("inline", False) != inline
    ):
        raise ComparisonError("Expected the requested maintained delivery layout")
    manifest = strict_json((package / package_skills.MANIFEST).read_bytes())
    selection = tuple(sorted(skill["id"] for skill in manifest["skills"]))
    return verified["collection_commit"], selection, verified.get("linux_cocoindex", False)


def _known_name(
    package: Path, target: str, skill: str, path: str, activation: bytes, guide: bytes, *, library: bool, embedded: bool
) -> dict[str, int]:
    """Count a prescribed set of reads separately from the captured activation."""
    entry = (package / ".agents/skills" / target / "SKILL.md").read_bytes()
    if not entry or entry not in activation:
        raise ComparisonError("Activation must contain the entire entrypoint for known-name accounting")
    manifest = strict_json((package / package_skills.MANIFEST).read_bytes())
    ids = [row["id"] for row in manifest["skills"] if row["maintained_entrypoint"] == path]
    if len(ids) != 1:
        raise ComparisonError("Expected one catalog ID for the requested guide")
    marker = f"Catalog ID `{ids[0]}`".encode()
    report = (package / "docs/benchmark-results.md").read_bytes()
    lines = report.splitlines(keepends=True)
    offsets = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == marker]
    if len(offsets) != 1:
        raise ComparisonError("Expected one benchmark section for the selected catalog ID")
    headings = [i for i, line in enumerate(lines) if line.startswith(b"## ")]
    start = max((i for i in headings if i < offsets[0]), default=-1)
    if start < 0:
        raise ComparisonError("Missing benchmark section heading")
    end = next((i for i in headings if i > offsets[0]), len(lines))
    status = sum(map(len, lines[start:end]))
    wrapper = len((package / "library/skills" / skill / "SKILL.md").read_bytes()) if library else 0
    if library and not wrapper:
        raise ComparisonError("Expected a nonempty library wrapper")
    body = 0 if embedded else len(guide)
    return {
        "wrapper_read_bytes": wrapper,
        "guide_read_bytes": body,
        "status_bytes": status,
        "full_report_bytes": len(report),
        "activation_plus_reads_bytes": len(activation) + wrapper + body + status,
    }


def compare(
    tree: str | None,
    skills: tuple[str, ...],
    direct: Path,
    library: Path,
    request_skill: str,
    *,
    inline: bool = False,
    compare_inline: Path | None = None,
    known_name: bool = False,
    archives: tuple[Path, ...] = (),
) -> dict[str, Any]:
    """Replay both layouts from one selection, then compare their neutral requests."""
    seen: native.RequestIds = set()
    workers: set[str] = set()
    installations: set[str] = set()
    baseline = None
    environment = None
    layouts = {}
    activations = {}
    path = f"{package_skills.MAINTAINED_ROOT}/{request_skill}/SKILL.md"
    guide = None
    runs = [("direct", direct, request_skill, inline), ("library", library, "skill-library", False)]
    if compare_inline is not None:
        if inline:
            raise ComparisonError("The reference direct capture must use linked delivery")
        runs.append(("inline", compare_inline, request_skill, True))
    if archives:
        if tree is not None or skills or len(archives) != len(runs):
            raise ComparisonError("Supply one ZIP per capture and omit tree selection")
    elif not tree or not skills:
        raise ComparisonError("Tree replay requires a tree and at least one skill ID")
    reference = None
    archive_identity = None
    for index, (name, folder, target, embedded) in enumerate(runs):
        source: Path | discovery.TreePreview
        if tree is not None:
            source = discovery.TreePreview(tree, skills, name == "library", embedded)
        else:
            source = archives[index]
        with discovery.replay_layout(source, folder, target) as (report, package):
            if isinstance(source, Path):
                identity = _archive_identity(source, package, report, library=name == "library", inline=embedded)
                if archive_identity is not None and archive_identity != identity:
                    raise ComparisonError("Archive commit, skill selection or packaged runtime differs")
                archive_identity = identity
                binding: dict[str, Any] = {
                    "archive_sha256": report["package"]["sha256"],
                    "manifest_sha256": hashlib.sha256((package / package_skills.MANIFEST).read_bytes()).hexdigest(),
                }
            else:
                binding = {"manifest_sha256": report["package"]["manifest_sha256"]}
            # Export can rewrite checkout links. Compare the delivered bytes in both layouts.
            rendered = (package / path).read_bytes()
            if not rendered or (guide is not None and guide != rendered):
                raise ComparisonError("Expected the same nonempty maintained guide in both layouts")
            guide = rendered
            staged_id, staged = _inputs(folder, report["requests_sha256"], seen, clean=False)
            activations[name] = _activation(staged)
            if known_name:
                binding["known_name"] = _known_name(
                    package,
                    target,
                    request_skill,
                    path,
                    activations[name],
                    guide,
                    library=name == "library",
                    embedded=embedded,
                )
        clean = report["package_free"]
        comparison = {
            key: report[key] for key in ("image_id", "resources", "client_sha256", "worker_sha256", "controller_sha256")
        }
        if environment is not None and environment != comparison:
            raise ComparisonError("Worker environments differ between layouts")
        environment = comparison
        workers.update((report["container_sha256"], clean["container_sha256"]))
        fresh_id, first = _inputs(folder / "clean", clean["requests_sha256"], seen, clean=True)
        installations.update((fresh_id, staged_id))
        if baseline is None:
            baseline = first["neutral"]
        if any(items != baseline for items in (first["neutral"], staged["neutral"], staged["restored"])):
            raise ComparisonError("Neutral inputs differ after removal of item IDs")
        sizes = _sizes(staged)
        if compare_inline is not None and name != "library":
            # The active prefix already equals installed. Compare every other input in full.
            inputs = [first, {phase: items for phase, items in staged.items() if phase != "active"}]
            if reference is not None and not native.same_json(reference, inputs):
                raise ComparisonError("Linked and inline inputs differ outside explicit activation")
            reference = inputs
        listing = sizes["visible"] - sizes["neutral"]
        control = report["request_control"]
        if listing != control["neutral_request"]["listing_bytes"]:
            raise ComparisonError("Observed listing increment differs from the verified listing")
        layouts[name] = {
            **binding,
            "requests_sha256": report["requests_sha256"],
            "clean_requests_sha256": clean["requests_sha256"],
            "listed": control["neutral_request"]["listed"],
            "activation_target": target,
            "message_bytes": sizes,
            "listing_bytes": listing,
            "listing_with_project_bytes": sizes["documented"] - sizes["neutral"],
            "explicit_activation_bytes": len(activations[name]),
        }
    if len(workers) != 2 * len(runs) or len(installations) != 2 * len(runs):
        raise ComparisonError("Expected distinct workers and installations for every layout")
    assert guide is not None
    if inline or compare_inline is not None:
        _, body = package_skills.parse(guide.decode())
        relocated = package_skills.citations.inline_body(body, path, f".agents/skills/{request_skill}/SKILL.md")
        if not relocated or relocated.encode() not in activations["direct" if inline else "inline"]:
            raise ComparisonError("Direct activation omitted the relocated guide body")
    if compare_inline is not None:
        if activations["inline"] == activations["direct"]:
            raise ComparisonError("Linked and inline activation messages are identical")
        layouts["inline"]["activation_delta_vs_linked_bytes"] = len(activations["inline"]) - len(activations["direct"])
    return {
        "ok": True,
        "schema_version": 1,
        **({"collection_commit": archive_identity[0]} if archive_identity else {"tree": tree}),
        "skills": len(archive_identity[1] if archive_identity else skills),
        "maintained_guide": {
            "direct_inline_body_verified": inline,
            "path": path,
            "sha256": hashlib.sha256(guide).hexdigest(),
            "bytes": len(guide),
            "verbatim_in_activation": {name: guide in payload for name, payload in activations.items()},
        },
        "environment": environment,
        "scope": (
            "Scripted first-request message text in UTF-8 bytes. "
            + ("Known-name file reads are prescribed, not observed. " if known_name else "")
            + "No model inference, token counts or task scores."
        ),
        "layouts": layouts,
        "neutral_bytes_saved_by_library": layouts["direct"]["listing_bytes"] - layouts["library"]["listing_bytes"],
        "bytes_saved_with_project_by_library": (
            layouts["direct"]["listing_with_project_bytes"] - layouts["library"]["listing_with_project_bytes"]
        ),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--tree", help="Git tree used by both discovery runs")
    source.add_argument(
        "--archives",
        type=Path,
        nargs="+",
        metavar="ZIP",
        help="Direct and library ZIPs, then the optional inline ZIP for --compare-inline",
    )
    parser.add_argument("--skill", action="append", default=[], help="Exact maintained ID. Repeat for each selection.")
    parser.add_argument("--direct", type=Path, required=True, help="Direct worker capture directory")
    parser.add_argument("--library", type=Path, required=True, help="Library worker capture directory")
    parser.add_argument("--request-skill", required=True, help="Installed name used for direct activation")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inline", action="store_true", help="Require a direct run with the guide body embedded")
    mode.add_argument("--compare-inline", type=Path, help="Also replay an embedded run against linked direct delivery")
    parser.add_argument(
        "--known-name", action="store_true", help="Also budget explicit activation and prescribed file reads by name"
    )
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = compare(
            args.tree,
            tuple(args.skill),
            args.direct,
            args.library,
            args.request_skill,
            inline=args.inline,
            known_name=args.known_name,
            compare_inline=args.compare_inline,
            archives=tuple(args.archives or ()),
        )
    except (OSError, ValueError, RuntimeError, BadZipFile, subprocess.SubprocessError) as error:
        # Verifier and filesystem exceptions can contain private paths or transcript text.
        if isinstance(error, ComparisonError):
            message = str(error)
        elif isinstance(error, OSError):
            message = "Cannot read a capture or package. Check file locations and permissions."
        elif isinstance(error, BadZipFile):
            message = "Invalid ZIP. Verify each package before replay."
        else:
            message = "Replay failed. Check each capture separately against its original package and client."
        print(json.dumps({"ok": False, "error": message}) if args.json else message)
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(result["scope"])
        guide = result["maintained_guide"]
        print(f"Maintained guide {guide['path']} ({guide['bytes']} bytes)")
        if guide["direct_inline_body_verified"]:
            print("Direct activation includes the complete guide body with relocated links.")
        if "inline" in result["layouts"]:
            delta = result["layouts"]["inline"]["activation_delta_vs_linked_bytes"]
            print(f"Verified inline guide body. Activation change versus linked delivery {delta:+d} bytes.")
        for name, row in result["layouts"].items():
            if "known_name" in row:
                budget = row["known_name"]["activation_plus_reads_bytes"]
                print(f"{name} activation plus prescribed reads {budget} bytes (known name, excludes listing)")
            print(
                f"{name} listing {row['listing_bytes']} bytes, with project guidance {row['listing_with_project_bytes']} bytes"
            )
            print(f"{name} activation contains the complete guide verbatim: {guide['verbatim_in_activation'][name]}")
        print(
            "Library savings in bytes (direct minus library) "
            f"listing {result['neutral_bytes_saved_by_library']:+d}, "
            f"with project guidance {result['bytes_saved_with_project_by_library']:+d}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
