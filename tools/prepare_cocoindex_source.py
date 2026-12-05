"""Prepare the source-locked local-only CocoIndex Code provider without installation."""

from __future__ import annotations

import argparse
import json
import tarfile
from pathlib import Path
from typing import Any

from _bootstrap_paths import checked_path
from prepare_crawl4ai_source import archive_files, digest, files, replace_once
from prepare_semantic_corpus import checked_output

ROOT = Path(__file__).resolve().parents[1]
INPUTS = "toolchains/cocoindex-code"


def adapt(source: dict[str, bytes], notice: bytes, version: str) -> dict[str, bytes]:
    result = source.copy()
    upstream_version, suffix = version.split("+", 1)
    release = tuple(int(part) for part in upstream_version.split("."))
    project = source["pyproject.toml"].decode("utf-8")
    project = replace_once(project, 'requires = ["hatchling", "hatch-vcs"]', 'requires = ["hatchling"]')
    project = replace_once(project, 'dynamic = ["version"]', f'version = "{version}"')
    project = replace_once(project, '"cocoindex[litellm]>=1.0.17,<1.1.0"', '"cocoindex>=1.0.17,<1.1.0"')
    project = replace_once(
        project,
        'packages = ["src/cocoindex_code"]\n',
        'packages = ["src/cocoindex_code"]\nartifacts = ["src/cocoindex_code/_version.py"]\n',
    )
    project = replace_once(
        project,
        '[tool.hatch.version]\nsource = "vcs"\nfallback-version = "999.0.0"\n\n'
        '[tool.hatch.build.hooks.vcs]\nversion-file = "src/cocoindex_code/_version.py"\n\n',
        "",
    )
    result["pyproject.toml"] = (
        "# Catalog local-only build: see src/cocoindex_code/CATALOG_BUILD_NOTICE.txt.\n" + project
    ).encode("utf-8")
    version_source = replace_once(
        source["src/cocoindex_code/_version.py"].decode("utf-8"),
        f"__version__ = version = '{upstream_version}'",
        f"__version__ = version = '{version}'",
    )
    version_source = replace_once(
        version_source,
        f"__version_tuple__ = version_tuple = {release!r}",
        f"__version_tuple__ = version_tuple = {(*release, suffix)!r}",
    )
    result["src/cocoindex_code/_version.py"] = (
        "# Catalog local-only build version; original archive remains source-locked.\n" + version_source
    ).encode("utf-8")
    shared = replace_once(
        source["src/cocoindex_code/shared.py"].decode("utf-8"), "trust_remote_code=True,", "trust_remote_code=False,"
    )
    result["src/cocoindex_code/shared.py"] = (
        "# Catalog local-only build: disable remote model code; see CATALOG_BUILD_NOTICE.txt.\n" + shared
    ).encode("utf-8")
    result["src/cocoindex_code/CATALOG_BUILD_NOTICE.txt"] = notice
    return result


def inputs(root: Path, archive: Path) -> tuple[dict[str, Any], dict[str, bytes]]:
    directory = root / INPUTS
    pin = json.loads((directory / "source.json").read_bytes())
    notice = (directory / "CATALOG_BUILD_NOTICE.txt").read_bytes()
    license_bytes = (directory / "LICENSE").read_bytes()
    if digest(notice) != pin["notice_sha256"] or digest(license_bytes) != pin["license_sha256"]:
        raise ValueError("CocoIndex provider license or change notice differs from its source pin")
    source = archive_files(archive.read_bytes(), pin)
    if {name: digest(raw) for name, raw in source.items()} != pin["original_source_sha256"]:
        raise ValueError("Original CocoIndex Code source inventory differs from its pin")
    if source["LICENSE"] != license_bytes:
        raise ValueError("Complete upstream Apache license differs")
    prepared = adapt(source, notice, pin["version"])
    if {name: digest(raw) for name, raw in prepared.items()} != pin["prepared_source_sha256"]:
        raise ValueError("Local-only provider adaptation differs from its qualified source")
    return pin, prepared


def prepare(root: Path, archive: Path, stage: Path, *, check: bool = False) -> dict[str, Any]:
    """Prepare or verify the exact local-only source inventory.

    Parameters
    ----------
    root : Path
        Collection checkout containing the source pin.
    archive : Path
        Pinned upstream source archive.
    stage : Path
        Dedicated source stage under the checkout workspace.
    check : bool, optional
        Verify an existing stage without creating source files.

    Returns
    -------
    dict[str, Any]
        Successful source identity, original and prepared file counts, and capability limits.

    Raises
    ------
    ValueError
        If the source stage or inventory differs from the admitted inputs.
    OSError
        If the archive or stage cannot be accessed.
    """
    root = root.resolve(strict=True)
    stage = checked_output(root, stage)
    if stage == root / ".venv":
        raise ValueError("Select a dedicated source stage under workspace .venv")
    pin, expected = inputs(root, archive)
    if not check:
        stage.mkdir(parents=True, exist_ok=False)
        for name, raw in expected.items():
            path = checked_path(stage, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    if files(stage) != {name: digest(raw) for name, raw in expected.items()}:
        raise ValueError("Prepared source stage differs from its exact admitted inventory")
    return {
        "ok": True,
        "upstream_version": pin["upstream_version"],
        "version": pin["version"],
        "original_source_files": len(pin["original_source_sha256"]),
        "prepared_source_files": len(expected),
        "cloud_embeddings_supported": False,
        "remote_model_code_supported": False,
        "dependencies_installed_by_this_tool": False,
        "agent_efficacy_scored": False,
    }


def build_parser() -> argparse.ArgumentParser:
    """Declare the local provider source preparation command.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the following inputs: Archive, stage, verification mode and output format.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Prepare or verify the exact staged CocoIndex source.

    Parameters
    ----------
    argv : list[str] or None, optional
        Command arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero for successful preparation or verification; one for a handled failure.
        The command prints the result as JSON when requested, otherwise as a Python mapping.

    Raises
    ------
    SystemExit
        If argparse displays help or rejects the normal command arguments.
    """
    args = build_parser().parse_args(argv)
    try:
        result = prepare(ROOT, args.archive, args.stage, check=args.check)
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError) as error:
        result = {"ok": False, "errors": [str(error)]}
    print(json.dumps(result, indent=2) if args.json else result)
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
