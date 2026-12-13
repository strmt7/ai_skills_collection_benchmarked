"""Materialize the recorded GitLab benchmark's native archives in an owned directory."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from urllib.request import HTTPRedirectHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
SNAPSHOT = "https://snapshot.ubuntu.com/ubuntu/20261213T070000Z"
CRATES = "https://static.crates.io/crates"
CHUNK_BYTES = 1024**2
BASENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+~-]*")


@dataclass(frozen=True)
class Archive:
    """One external archive with frozen bytes and a scoped local path."""

    path: PurePosixPath
    url: str
    size: int
    sha256: str

    def __post_init__(self) -> None:
        if (
            not all(BASENAME.fullmatch(part) for part in self.path.parts)
            or not re.fullmatch(r"[a-f0-9]{64}", self.sha256)
            or type(self.size) is not int
            or not 0 < self.size <= 256 * CHUNK_BYTES
        ):
            raise ValueError(f"Invalid archive lock for {self.path}")


class RejectRedirect(HTTPRedirectHandler):
    """Keep downloads on the exact frozen publisher endpoints."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """Refuse an HTTP redirect."""
        return None


def load_archives() -> tuple[list[Archive], dict[str, str]]:
    """Read the recorded Ubuntu and Rust lock graphs and their exact digests."""
    package_bytes = (HERE / "ubuntu-lock.json").read_bytes()
    crate_bytes = (HERE / "rust-lock.json").read_bytes()
    apt = json.loads(package_bytes)
    rust = json.loads(crate_bytes)
    archives = []
    for row in apt["packages"]:
        source = PurePosixPath(row["path"])
        if (
            source.parts[:2] not in {("pool", "main"), ("pool", "universe")}
            or not all(BASENAME.fullmatch(part) for part in source.parts)
            or source.suffix != ".deb"
        ):
            raise ValueError(f"Invalid Ubuntu package path {source}")
        archive = Archive(
            PurePosixPath("context", "packages", source.name), f"{SNAPSHOT}/{source}", row["bytes"], row["sha256"]
        )
        archives.append(archive)
    if len(archives) != apt["package_count"] or sum(archive.size for archive in archives) != apt["archive_bytes"]:
        raise ValueError("Ubuntu archive count or byte budget differs from its lock")
    for row in rust["crate_packages"]:
        name = row["name"]
        filename = row["filename"]
        if (
            not BASENAME.fullmatch(name)
            or not BASENAME.fullmatch(filename)
            or filename != f"{name}-{row['version']}.crate"
        ):
            raise ValueError("Invalid locked crate name")
        archive = Archive(PurePosixPath("crates", filename), f"{CRATES}/{name}/{filename}", row["bytes"], row["sha256"])
        if archive.url != row["url"]:
            raise ValueError(f"Invalid locked source for {filename}")
        archives.append(archive)
    folded = {archive.path.as_posix().casefold() for archive in archives}
    if not archives or len(archives) > 384 or len(folded) != len(archives):
        raise ValueError("Archive set is empty, oversized or contains duplicate paths")
    if sum(archive.size for archive in archives) > 512 * CHUNK_BYTES:
        raise ValueError("Archive set exceeds its physical byte budget")
    return archives, {
        "ubuntu_lock_sha256": hashlib.sha256(package_bytes).hexdigest(),
        "rust_lock_sha256": hashlib.sha256(crate_bytes).hexdigest(),
    }


def download(archive: Archive, destination: Path) -> None:
    """Stream a single exact verified archive into private staging."""
    request = Request(archive.url, headers={"Accept-Encoding": "identity", "User-Agent": "AI-Skills-Research"})
    deadline = time.monotonic() + 180
    digest = hashlib.sha256()
    remaining = archive.size
    target = destination.joinpath(*archive.path.parts)
    opener = build_opener(RejectRedirect)
    with opener.open(request, timeout=15) as response:
        if response.status != 200 or response.geturl() != archive.url:
            raise ValueError(f"Unexpected response for {archive.url}")
        with target.open("xb") as file:
            while block := response.read1(min(CHUNK_BYTES, remaining + 1)):
                remaining -= len(block)
                if remaining < 0 or time.monotonic() > deadline:
                    raise ValueError(f"Archive exceeded its byte or time budget: {archive.path}")
                digest.update(block)
                file.write(block)
    if remaining or digest.hexdigest() != archive.sha256:
        raise ValueError(f"Archive differs from its frozen identity: {archive.path}")


def prepare(output: Path) -> dict[str, str | int]:
    """Publish a complete verified archive set and its offline build context."""
    archives, locks = load_archives()
    total_bytes = sum(archive.size for archive in archives)
    volume = next(parent for parent in output.parents if parent.is_dir())
    if shutil.disk_usage(volume).free < total_bytes + 64 * CHUNK_BYTES:
        raise ValueError("Insufficient free space for the frozen archives")
    dockerfile = HERE / "Dockerfile"
    recipe = dockerfile.read_bytes()
    label = f"LABEL org.ai-skills-benchmarked.ubuntu-build-lock={locks['ubuntu_lock_sha256']}"
    if label.encode("ascii") not in recipe.splitlines():
        raise ValueError("Dockerfile describes a different Ubuntu package lock")
    output.mkdir(parents=True)
    with TemporaryDirectory(prefix="staging-", dir=output) as directory:
        staging = Path(directory) / "inputs"
        packages = staging / "context" / "packages"
        packages.mkdir(parents=True)
        (staging / "crates").mkdir()
        with ThreadPoolExecutor(max_workers=4) as workers:
            futures = [workers.submit(download, archive, staging) for archive in archives]
            try:
                for future in as_completed(futures):
                    future.result()
            except BaseException:
                for future in futures:
                    future.cancel()
                raise
        checks = sorted(
            f"{archive.sha256}  {archive.path.name}" for archive in archives if archive.path.suffix == ".deb"
        )
        (packages / "packages.sha256").write_text("\n".join(checks) + "\n", encoding="ascii", newline="\n")
        (staging / "context" / "Dockerfile").write_bytes(recipe)
        result: dict[str, str | int] = {
            "archives": len(archives),
            "archive_bytes": total_bytes,
            "snapshot": SNAPSHOT,
            **locks,
            "dockerfile_sha256": hashlib.sha256(recipe).hexdigest(),
        }
        (staging / "receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        staging.rename(output / "inputs")
    return result


def build_parser() -> argparse.ArgumentParser:
    """Define the isolated archive preparation command."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New directory for verified inputs")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Return a machine-readable result after all archives verify."""
    args = build_parser().parse_args(argv)
    try:
        result = prepare(args.output.absolute())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Native input preparation failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
