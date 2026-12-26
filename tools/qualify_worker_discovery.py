"""Check a verified ZIP or maintained Git tree inside an offline, disposable benchmark container."""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import re
import tarfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, TypedDict
from zipfile import BadZipFile

import _worker_request_check as requests
import package_skills
from _bootstrap_archive import member_identity
from _native_benchmark_runtime import (
    ContainerLease,
    DockerClient,
    LeaseResources,
    NativeInputFile,
    stage_inputs,
    write_json,
)
from _trial_transcript import strict_json
from qualify_trial_context import same_json


class ExecutablePin(TypedDict):
    bytes: int
    sha256: str


ROOT = Path(__file__).resolve().parents[1]
WORKER = Path(__file__).with_name("_discovery_worker.py")
VERSION = "0.180.0"
IMAGE = "docker.io/library/python@sha256:080b4f1282edb604b21e61dfca35d1d215ed6cd1c17de27ccfc34e6fadc4ee49"
ARCHIVE_BYTES = 163489578
ARCHIVE = {"bytes": ARCHIVE_BYTES, "sha256": "237ce4730665925c4d49d870daf3a26605a24fdc60987abc939c47085ab44571"}
BINARY: ExecutablePin = {
    "bytes": 317412152,
    "sha256": "046cfe6da4cb02263537141873d63f8a7b457062aabc4a47d99a08c37ccec51b",
}
MEMBER = "package/vendor/x86_64-unknown-linux-musl/bin/codex"
HELPER = "codex-code-mode-host"
BWRAP: ExecutablePin = {
    "bytes": 492984,
    "sha256": "91a245ea678a7ae642f383a22576c3c476d0d6d3e2321a553f3ed8d4d487ed74",
}
HELPER_PIN: ExecutablePin = {
    "bytes": 58960408,
    "sha256": "9bfdaf2e6b076332cef23bc463e7546688400a5cb2ea9ccce45d31c0be907012",
}
PROJECT = "/workspace/project"
PROFILE = "/workspace/profile"
PHASES = ("empty", "outside", "fixtures", "reset", "installed", "repeat", "removed")
COMMAND_WARNING = "Codex's Linux sandbox uses bubblewrap and needs access to create user namespaces."
BUNDLED_WARNING = (
    "Codex could not find bubblewrap on PATH. Install bubblewrap with your OS package manager. "
    "See the sandbox prerequisites: https://developers.openai.com/codex/concepts/sandboxing#prerequisites. "
    "Codex will use the bundled bubblewrap in the meantime."
)
FIXTURE_WARNING = (
    "Project-local config, hooks, and exec policies are disabled in the following folders until the project "
    f"is trusted, but skills still load.\n    1. {PROJECT}/.codex\n"
    f"       To load project-local config, hooks, and exec policies, add {PROJECT} as a trusted project in "
    f"{PROFILE}/config.toml.\n"
)
MIB = 1024**2


def download_client(target: Path) -> None:
    """Acquire the pinned official Linux package only when no local archive was supplied."""
    connection = http.client.HTTPSConnection("registry.npmjs.org", timeout=30)
    deadline = time.monotonic() + 180
    try:
        connection.request("GET", f"/@openai/codex/-/codex-{VERSION}-linux-x64.tgz")
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Unexpected npm response {response.status}")
        with target.open("xb") as output:
            while block := response.read(256 * 1024):
                if time.monotonic() > deadline or output.tell() + len(block) > ARCHIVE_BYTES:
                    raise ValueError("Client download exceeded budget")
                output.write(block)
    finally:
        connection.close()


def prepare_client(
    directory: Path, archive: Path | None, *, with_helper: bool = False, with_bwrap: bool = False
) -> NativeInputFile:
    """Verify the original package and each executable supplied to the lease."""
    if archive is None:
        archive = directory / "codex.tgz"
        download_client(archive)
    expected = {MEMBER: BINARY}
    if with_helper:
        expected[MEMBER + "-code-mode-host"] = HELPER_PIN
    if with_bwrap:
        expected[MEMBER.rsplit("/", 2)[0] + "/codex-resources/bwrap"] = BWRAP
    with archive.open("rb") as stream:
        if archive.stat().st_size != ARCHIVE["bytes"] or member_identity(stream) != ARCHIVE:
            raise ValueError("Unexpected client archive")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r|gz") as package:
            for entry in package:
                pin = expected.pop(entry.name, None)
                if pin is None:
                    continue
                target = directory / Path(entry.name).name
                binary = package.extractfile(entry) if entry.isfile() and entry.size == pin["bytes"] else None
                if binary is None:
                    raise ValueError("Invalid client member")
                with binary, target.open("xb") as output:
                    identity = member_identity(binary, output)
                if identity != pin:
                    raise ValueError("Unexpected executable")
                if not expected:
                    return NativeInputFile(directory / "codex", BINARY["bytes"], BINARY["sha256"])
    raise ValueError("Missing client executable")


def catalog(rows: list[dict[str, Any]]) -> dict[str, tuple[str, str, str]]:
    """Validate initialization and force-reloaded skill data, including disabled entries."""
    replies = [row for row in rows if "id" in row]
    if (
        len(replies) != 2
        or rows[-1] is not replies[-1]
        or any(
            set(row) != {"id", "result"}
            or type(row["id"]) is not int
            or row["id"] != index
            or not isinstance(row["result"], dict)
            for index, row in enumerate(replies, 1)
        )
    ):
        raise ValueError("Unexpected discovery response sequence")
    init = replies[0]["result"]
    if (
        init.get("codexHome") != PROFILE
        or init.get("platformOs") != "linux"
        or not str(init.get("userAgent")).startswith(f"trial-qualification/{VERSION} ")
    ):
        raise ValueError("Unexpected worker identity or profile")
    data = replies[1]["result"].get("data")
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        raise ValueError("Expected one workspace inventory")
    listing = data[0]
    skills = listing.get("skills")
    if listing.get("cwd") != PROJECT or listing.get("errors") != [] or not isinstance(skills, list):
        raise ValueError("Worker discovery failed")
    result = {}
    for skill in skills:
        if (
            not isinstance(skill, dict)
            or skill.get("enabled") is not True
            or skill.get("pluginId") is not None
            or not isinstance(skill.get("path"), str)
            or skill["path"] in result
            or not isinstance(skill.get("name"), str)
            or not isinstance(skill.get("description"), str)
            or skill.get("scope") not in ("repo", "user")
        ):
            raise ValueError("Unusable native skill record")
        result[skill["path"]] = (skill["name"], skill["scope"], skill["description"])
    return result


def verify_discovery(raw: bytes, entrypoints: dict[str, str] | None, *, command_worker: bool = False) -> dict[str, int]:
    """Compare native paths, names, scopes and descriptions against independently expected controls."""
    phases = ("empty",) if entrypoints is None else PHASES
    if command_worker and entrypoints is not None:
        raise ValueError("Command discovery requires a package-free worker")
    # Only the command worker puts the standalone helper on PATH. The fixture
    # phase alone creates the project-local .codex directory.
    warning = COMMAND_WARNING if command_worker else BUNDLED_WARNING
    installed = {
        f"{PROJECT}/.agents/skills/{name}/SKILL.md": (name, "repo", description)
        for name, description in (entrypoints or {}).items()
    }
    if entrypoints is not None and (not installed or len(installed) != len(entrypoints)):
        raise ValueError("Expected distinct installed entrypoints")
    expected = {
        "outside": {
            "/workspace/home/.agents/skills/outside-user/SKILL.md": (
                "outside-user",
                "user",
                "Check fixture outside-user.",
            )
        },
        "fixtures": {
            f"{PROFILE}/skills/profile-slot/SKILL.md": ("profile-slot", "user", "Check fixture profile-slot."),
            f"{PROJECT}/.agents/skills/project-slot/SKILL.md": ("project-slot", "repo", "Check fixture project-slot."),
            f"{PROJECT}/.codex/skills/layer-slot/SKILL.md": ("layer-slot", "repo", "Check fixture layer-slot."),
        },
        "installed": installed,
        "repeat": installed,
    }
    groups: dict[str, list[dict[str, Any]]] = {}
    for line in raw.splitlines():
        item = strict_json(line)
        if not isinstance(item, dict) or item.get("phase") not in PHASES or not isinstance(item.get("reply"), str):
            raise ValueError("Unexpected observation")
        phase = item["phase"]
        row = strict_json(item["reply"])
        if not isinstance(row, dict) or (phase in groups and phase != next(reversed(groups))):
            raise ValueError("Malformed or out-of-order discovery")
        if "id" not in row:
            params = row.get("params")
            if not isinstance(params, dict) or not (
                (row.get("method") == "remoteControl/status/changed" and params.get("status") == "disabled")
                or (
                    row.get("method") == "configWarning"
                    and (
                        params == {"summary": warning, "details": None}
                        or (phase == "fixtures" and params == {"summary": FIXTURE_WARNING, "details": None})
                    )
                )
            ):
                raise ValueError("Unexpected native notification")
        groups.setdefault(phase, []).append(row)
    if tuple(groups) != phases:
        raise ValueError("Incomplete discovery sequence")
    for phase, rows in groups.items():
        if catalog(rows) != expected.get(phase, {}):
            raise ValueError(f"Unexpected inventory during {phase}")
    if installed and groups["installed"][-1] != groups["repeat"][-1]:
        raise ValueError("Repeated discovery returned changed metadata")
    return {phase: len(expected.get(phase, {})) for phase in phases}


def clean_inventory() -> dict[str, str]:
    return {
        "codex": BINARY["sha256"],
        HELPER: HELPER_PIN["sha256"],
        "worker.py": hashlib.sha256(WORKER.read_bytes()).hexdigest(),
        **{name: hashlib.sha256(WORKER.with_name(name).read_bytes()).hexdigest() for name in requests.SOURCES},
    }


def verify_clean_discovery(raw: bytes) -> dict[str, int]:
    inventory, _, replies = raw.partition(b"\n")
    if strict_json(inventory) != clean_inventory():
        raise ValueError("Unexpected files in the package-free worker")
    return verify_discovery(replies, None)


def worker_profile(with_helper: bool) -> tuple[int, LeaseResources]:
    """Use the same lease duration and resource limits for execution and replay."""
    resources = LeaseResources(
        memory_bytes=(1024 if with_helper else 768) * MIB,
        tmpfs_bytes=(512 if with_helper else 432) * MIB,
        executable_workspace=True,
        pids_limit=80,
        repository_workspace=True,
        repository_bytes=128 * MIB,
        repository_executable=True,
    )
    return (360 if with_helper else 180), resources


@contextmanager
def worker_command(
    client: DockerClient,
    output: Path,
    inputs: dict[str, bytes | NativeInputFile],
) -> Iterator[list[str]]:
    """Deliver pinned inputs and own the container through cleanup."""
    with_helper = HELPER in inputs
    seconds, resources = worker_profile(with_helper)
    lease = ContainerLease(client, output / "stage.json", seconds=seconds, resources=resources)
    try:
        identity = lease.create()
        lease.start()
        stage_inputs(
            lease,
            output / "inputs",
            inputs,
            maximum_bytes=(440 if with_helper else 384) * MIB,
            retain_packet=False,
            timeout=80,
        )
        client.run(
            "prepare",
            [
                "container",
                "exec",
                "--user=0:0",
                identity,
                "python",
                "-I",
                "-B",
                "-c",
                "import os;os.chmod('/tmp/benchmark-inputs/codex',0o555);os.chmod('/workspace',0o1777)"
                + (";os.chmod('/tmp/benchmark-inputs/codex-code-mode-host',0o555)" if with_helper else "")
                + (";os.chmod('/tmp/benchmark-inputs/bwrap',0o555)" if "bwrap" in inputs else ""),
            ],
        )
        yield [
            "container",
            "exec",
            "--user=65534:65534",
            identity,
            "python",
            "-I",
            "-B",
            "/tmp/benchmark-inputs/worker.py",
        ]
    finally:
        lease.close()
    if strict_json((output / "stage.json").read_bytes())["stage"] != "closed":
        raise ValueError("Incomplete worker cleanup")


def inspect_package(
    client: DockerClient,
    output: Path,
    inputs: dict[str, bytes | NativeInputFile],
    entries: dict[str, str] | None,
    selected: tuple[str, bytes] | None = None,
) -> None:
    """Stop the worker and verify its removal before returning any result."""
    clean = entries is None
    if clean and (not selected or inputs.keys() != clean_inventory().keys()):
        raise ValueError("Package-free worker requires only the client and probe files")
    with worker_command(client, output, inputs) as command:
        flags = ["--clean"] if clean else []
        raw = client.run("discovery", [*command, *flags], timeout=60)
        if clean:
            verify_clean_discovery(raw)
        else:
            verify_discovery(raw, entries)
        if selected:
            client.run("requests", [*command, selected[0], *flags], timeout=165)


def expected_entries(tree: Path, package: dict[str, Any], manifest: dict[str, Any]) -> dict[str, str]:
    """Derive the public entrypoints from the validated package layout."""
    entries = list(package_skills.TOOL_SKILLS)
    if package.get("library"):
        entries.append("skill-library")
    else:
        entries.extend(Path(skill["entrypoint"]).parent.name for skill in manifest["skills"])
    descriptions: dict[str, str] = {}
    for name in entries:
        path = tree / ".agents/skills" / name / "SKILL.md"
        metadata, _ = package_skills.parse(path.read_text(encoding="utf-8"))
        description = metadata.get("description")
        if (
            metadata.get("name") != name
            or name in descriptions
            or not isinstance(description, str)
            or not description.strip()
        ):
            raise ValueError("Invalid or duplicate installed skill metadata")
        descriptions[name] = description
    return descriptions


def selected_entry(tree: Path, entries: dict[str, str], skill: str | None) -> tuple[str, bytes] | None:
    if skill is None:
        return None
    if skill not in entries or skill in package_skills.TOOL_SKILLS:
        raise ValueError("Select one installed subject entrypoint or the library router")
    return skill, (tree / ".agents/skills" / skill / "SKILL.md").read_bytes()


@dataclass(frozen=True)
class TreePreview:
    tree: str
    skills: tuple[str, ...]
    library: bool
    inline: bool = False


def prepare_layout(source: Path | TreePreview, tree: Path) -> dict[str, Any]:
    """Materialize only inside the caller's disposable worker staging directory."""
    if isinstance(source, Path):
        return package_skills.extract(source, tree)
    tree.mkdir()
    total = 0

    def observe(name: str, data: bytes) -> None:
        nonlocal total
        total += len(data)
        if total > 64 * MIB:
            raise ValueError("Discovery requires a package of at most 64 MiB uncompressed")
        destination = tree / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)

    summary = package_skills._render_layout(
        ROOT,
        source.tree,
        list(source.skills),
        None,
        maintained=True,
        library=source.library,
        inline=source.inline,
        linux_cocoindex=False,
        observe=observe,
    )
    if hashlib.sha256((tree / package_skills.MANIFEST).read_bytes()).hexdigest() != summary["manifest_sha256"]:
        raise ValueError("Staged tree manifest differs from the rendered layout")
    return {
        "collection_tree": source.tree,
        "library": source.library,
        **({"inline": True} if source.inline else {}),
        "variant": "maintained",
        **summary,
    }


def qualify(
    archive: Path | TreePreview, runtime: Path, output: Path, client_archive: Path | None, skill: str | None = None
) -> dict[str, Any]:
    """Measure inventory and optionally first requests without a model or sign-in."""
    output = output.resolve()
    if not output.is_relative_to(ROOT / ".venv") or output.exists():
        raise ValueError("Use a new discovery directory under .venv")
    declaration = runtime.read_bytes()
    spec = strict_json(declaration)
    if (
        not isinstance(spec, dict)
        or spec.get("image_reference") != IMAGE
        or not same_json(spec.get("schema_version"), 1)
    ):
        raise ValueError("Use the pinned Linux worker manifest")
    output.mkdir(parents=True)
    (output / "runtime.json").write_bytes(declaration)
    with TemporaryDirectory(dir=output) as temp:
        scratch = Path(temp)
        tree = scratch / "package"
        package = prepare_layout(archive, tree)
        manifest = strict_json((tree / package_skills.MANIFEST).read_bytes())
        entries = expected_entries(tree, package, manifest)
        selected = selected_entry(tree, entries, skill)
        worker = WORKER.read_bytes()
        inputs: dict[str, bytes | NativeInputFile] = {"worker.py": worker}
        total = 0
        for name in [*manifest["files"], package_skills.MANIFEST]:
            path = tree / name
            with path.open("rb") as stream:
                info = member_identity(stream)
            total += info["bytes"]
            if total > 64 * MIB:
                raise ValueError("Discovery requires a package of at most 64 MiB uncompressed")
            if name != package_skills.MANIFEST and any(manifest["files"][name][k] != v for k, v in info.items()):
                raise ValueError("Installed package changed before staging")
            inputs["package/" + name] = NativeInputFile(path, info["bytes"], info["sha256"])
        inputs["codex"] = prepare_client(scratch, client_archive, with_helper=bool(selected))
        if selected:
            inputs[HELPER] = NativeInputFile(scratch / HELPER, HELPER_PIN["bytes"], HELPER_PIN["sha256"])
            for source in requests.SOURCES:
                inputs[source] = WORKER.with_name(source).read_bytes()
            clean = output / "clean"
            clean.mkdir()
            client = DockerClient(ROOT, clean / "client", output / "runtime.json")
            inspect_package(client, clean, {key: inputs[key] for key in clean_inventory()}, None, selected)
        client = DockerClient(ROOT, output / "client", output / "runtime.json")
        inspect_package(client, output, inputs, entries, selected)
    return report(package, worker, measurements(output, entries, selected))


def report(package: dict[str, Any], worker: bytes, measured: dict[str, Any]) -> dict[str, Any]:
    return {
        "ok": True,
        "scope": "offline_tree_discovery" if "collection_tree" in package else "offline_package_discovery",
        "worker_sha256": hashlib.sha256(worker).hexdigest(),
        "controller_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "client_version": VERSION,
        "client_sha256": BINARY["sha256"],
        "image_reference": IMAGE,
        "package": package,
        "model_inferences": 0,
        "complete_trial_boundary_qualified": False,
        **measured,
    }


def read_worker(
    directory: Path, entries: dict[str, str] | None, requests_expected: bool
) -> tuple[dict[str, Any], bytes]:
    stage_bytes = (directory / "stage.json").read_bytes()
    stage = strict_json(stage_bytes)
    packet = strict_json((directory / "inputs/stdout.native").read_bytes())
    if not isinstance(stage, dict) or stage.get("stage") != "closed" or not isinstance(packet, dict):
        raise ValueError("Incomplete lease or input receipt")
    seconds, resources = worker_profile(requests_expected)
    identity = stage.get("container_id")
    image = stage.get("image_id")
    if (
        not same_json(stage.get("schema_version"), 2)
        or not isinstance(identity, str)
        or not re.fullmatch(r"[0-9a-f]{64}", identity)
        or not isinstance(image, str)
        or not re.fullmatch(r"sha256:[0-9a-f]{64}", image)
        or not same_json(stage.get("lease_seconds"), seconds)
        or not same_json(stage.get("resources"), asdict(resources))
    ):
        raise ValueError("Invalid discovery worker lease or resource profile")
    digest = packet.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Missing or malformed input digest")
    responses = list((directory / "client").glob("*-discovery.stdout.native"))
    if len(responses) != 1 or responses[0].stat().st_size > 2 * MIB:
        raise ValueError("Expected one bounded native discovery capture")
    raw = responses[0].read_bytes()
    measured: dict[str, Any] = {
        "counts": verify_clean_discovery(raw) if entries is None else verify_discovery(raw, entries),
        "packet_sha256": digest,
        "responses_sha256": hashlib.sha256(raw).hexdigest(),
        "stage_sha256": hashlib.sha256(stage_bytes).hexdigest(),
        "container_sha256": hashlib.sha256(identity.encode()).hexdigest(),
        "image_id": image,
        "resources": stage["resources"],
    }
    transcripts = list((directory / "client").glob("*-requests.stdout.native"))
    if len(transcripts) != int(requests_expected):
        raise ValueError("Request control selection differs from the capture")
    if not requests_expected:
        return measured, b""
    if transcripts[0].stat().st_size > 2 * MIB:
        raise ValueError("Oversized request transcript")
    transcript = transcripts[0].read_bytes()
    measured["requests_sha256"] = hashlib.sha256(transcript).hexdigest()
    return measured, transcript


def measurements(directory: Path, entries: dict[str, str], selected: tuple[str, bytes] | None) -> dict[str, Any]:
    """Reconstruct both live and archived results from the same native captures."""
    measured, transcript = read_worker(directory, entries, selected is not None)
    if selected:
        baseline, clean = read_worker(directory / "clean", None, True)
        if any(measured[key] == baseline[key] for key in ("container_sha256", "packet_sha256")):
            raise ValueError("Workers must have distinct containers and staged inputs")
        for key in ("image_id", "resources"):
            if not measured[key] or not same_json(measured[key], baseline[key]):
                raise ValueError("Workers must have matching images and resources")
        measured["package_free"] = baseline
        measured["request_control"] = requests.verify(
            transcript,
            *selected,
            clean=clean,
            names=list(entries),
            document=package_skills.project_instructions(selected[0] == "skill-library"),
        )
    elif (directory / "clean").exists():
        raise ValueError("Unexpected package-free control")
    return measured


@contextmanager
def replay_layout(
    archive: Path | TreePreview, directory: Path, skill: str | None
) -> Iterator[tuple[dict[str, Any], Path]]:
    """Keep the exact rendered files available to the caller only after successful offline replay."""
    with TemporaryDirectory() as temp:
        tree = Path(temp) / "package"
        package = prepare_layout(archive, tree)
        entries = expected_entries(tree, package, strict_json((tree / package_skills.MANIFEST).read_bytes()))
        selected = selected_entry(tree, entries, skill)
        measured = measurements(directory, entries, selected)
        result = report(package, WORKER.read_bytes(), measured)
        saved = strict_json((directory / "result.json").read_bytes())
        if not same_json(saved, result):
            raise ValueError("Stored result differs from the current client, package or discovery evidence")
        yield result, tree


def check(archive: Path | TreePreview, directory: Path, skill: str | None = None) -> dict[str, Any]:
    """Reconcile the archived observations offline, without starting a worker."""
    with replay_layout(archive, directory, skill) as (result, _):
        return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path, help="Verified commit-backed ZIP")
    source.add_argument("--tree", help="Full Git tree ID for temporary maintained-skill discovery")
    parser.add_argument("--skill", action="append", help="Exact maintained ID for --tree. Repeat to add skills.")
    parser.add_argument("--library", action="store_true", help="Preview the library layout with --tree")
    parser.add_argument("--inline", action="store_true", help="Preview embedded guide bodies with a direct tree")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path, help="Fresh directory under .venv")
    action.add_argument("--check", type=Path, help="Recheck an existing capture directory offline")
    parser.add_argument("--runtime", type=Path, help="Schema 1 runtime declaration for a live check")
    parser.add_argument("--client-archive", type=Path, help="Pre-fetched official Linux x64 npm tarball")
    parser.add_argument(
        "--request-skill", help="Also verify scripted first requests for this installed skill or router"
    )
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    source: Path | TreePreview
    if args.tree is not None:
        if not args.skill:
            parser.error("--tree requires at least one --skill")
        if args.library and args.inline:
            parser.error("--inline requires a direct tree")
        source = TreePreview(args.tree, tuple(args.skill), args.library, args.inline)
    else:
        if args.skill or args.library or args.inline:
            parser.error("--skill, --inline and --library require --tree")
        source = args.archive
    if args.check and (args.runtime or args.client_archive):
        parser.error("--check uses only --archive and the existing capture")
    if args.output and not args.runtime:
        parser.error("--output requires --runtime")
    try:
        if args.check:
            result = check(source, args.check, args.request_skill)
        else:
            result = qualify(source, args.runtime, args.output, args.client_archive, args.request_skill)
            write_json(args.output / "result.json", result)
    except (OSError, RuntimeError, ValueError, tarfile.TarError, BadZipFile, http.client.HTTPException) as error:
        print(json.dumps({"ok": False, "error": str(error)}) if args.json else str(error))
        return 1
    print(json.dumps(result, indent=2) if args.json else f"Verified inventory for {result['package']['skills']} skills")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
