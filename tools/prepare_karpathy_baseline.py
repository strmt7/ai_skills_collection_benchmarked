"""Restore the frozen third-party comparison input without installing or running it."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
REPO = "multica-ai/andrej-karpathy-skills"
REVISION = "2c606141936f1eeef17fa3043a72095b4765b9c2"
SOURCE = "skills/karpathy-guidelines/SKILL.md"
PAGE = f"https://github.com/{REPO}/blob/{REVISION}/{SOURCE}"
URL = f"https://api.github.com/repos/{REPO}/contents/{SOURCE}?ref={REVISION}"
DIGEST = "6e22cc54cb02a5e98ae42d06d9d7292db0c1b43894831b32879beb0166b2aea7"
TARGET = ".venv/research-state/karpathy-baseline.md"
SIZE = 2518


def check_protocols(root: Path) -> None:
    """Reject drift in either comparison arm before accessing the cache or network."""
    expected = {"path": TARGET, "sha256": DIGEST, "source_url": PAGE, "license_declared_in_skill": "MIT"}
    for version in (1, 2):
        path = root / f"benchmarks/agent-effectiveness/development/protocol-v{version}.json"
        conditions = strict_json(path.read_bytes())["conditions"]
        if conditions["karpathy"]["skills"] != [expected] or conditions["default"]["skills"] != []:
            raise ValueError(f"Unexpected comparison inputs in {path.name}")


def verify(content: bytes) -> None:
    """Compare exact bytes, without newline conversion or frontmatter removal."""
    if len(content) != SIZE or hashlib.sha256(content).hexdigest() != DIGEST:
        raise ValueError("Karpathy input differs from the frozen baseline")


def download() -> bytes:
    """Read the pinned GitHub Contents API response with a bounded payload."""
    limit = 16384
    with urlopen(URL, timeout=15) as response:
        if response.status != 200 or response.url != URL:
            raise ValueError("Unexpected GitHub response for the baseline")
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Oversized baseline response")
    record = strict_json(raw)
    if (
        record["html_url"] != PAGE
        or record["path"] != SOURCE
        or record["type"] != "file"
        or record["encoding"] != "base64"
        or record["size"] != SIZE
        or not isinstance(record["content"], str)
    ):
        raise ValueError("Unexpected GitHub baseline metadata")
    content = base64.b64decode(record["content"].replace("\n", ""), validate=True)
    verify(content)
    return content


def prepare(root: Path, *, check: bool) -> bool:
    """Verify both protocols and return whether this invocation created the input."""
    check_protocols(root)
    target = root / TARGET
    if target.resolve() != target:
        raise ValueError("Expected an unredirected baseline cache path")
    acquired = False
    if not check and not target.exists():
        content = download()
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as scratch:
            staged = Path(scratch) / target.name
            staged.write_bytes(content)
            try:
                if os.name == "nt":
                    staged.rename(target)
                else:
                    os.link(staged, target)
                acquired = True
            except FileExistsError:
                # A concurrent writer won. Verify its bytes before accepting it.
                pass
    if not target.is_file() or target.resolve() != target:
        raise ValueError("Missing or redirected baseline file. Run prepare_karpathy_baseline.py without --check")
    with target.open("rb") as stream:
        verify(stream.read(SIZE + 1))
    return acquired


def build_parser() -> argparse.ArgumentParser:
    """Describe the pinned input and offline check."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Offline verification only, without writing any files")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable result")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Materialize or check the reference without running an experiment."""
    args = build_parser().parse_args(argv)
    try:
        acquired = prepare(ROOT, check=args.check)
    except (HTTPException, OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}) if args.json else str(exc))
        return 1
    result = {"ok": True, "path": TARGET, "sha256": DIGEST, "source": PAGE, "acquired": acquired}
    print(json.dumps(result) if args.json else f"Verified {TARGET} ({DIGEST})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
