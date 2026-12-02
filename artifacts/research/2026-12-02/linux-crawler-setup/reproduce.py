"""Replay managed Linux Crawl4AI installation, reuse and relocation with pinned inputs."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4]


def invoke(home: Path, *arguments: str | Path, succeeds: bool = True) -> dict[str, Any]:
    result = subprocess.run(
        [sys.executable, "-B", str(ROOT / "tools/setup_crawl4ai_linux.py"), "--home", str(home), *map(str, arguments)],
        cwd=ROOT,
        capture_output=True,
        timeout=1500,
        check=False,
    )
    value = json.loads(result.stdout)
    if value.get("ok") is not succeeds or result.returncode != int(not succeeds):
        raise ValueError(f"Unexpected crawler result for {arguments[0]!r}: {value!r}")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path, help="New directory for all retained profiles")
    parser.add_argument("--wheel", required=True, type=Path)
    parser.add_argument("--browser-cache", required=True, type=Path)
    parser.add_argument("--uv", required=True, type=Path)
    parser.add_argument("--uv-cache", required=True, type=Path)
    parser.add_argument("--download-browser", action="store_true", help="Also exercise the official online install")
    args = parser.parse_args()
    work = args.work.absolute()
    work.mkdir(mode=0o700)
    artifacts = ["--wheel", args.wheel, "--uv", args.uv, "--uv-cache", args.uv_cache]
    cached = [*artifacts, "--offline", "--browser-cache", args.browser_cache]
    first = work / "initial"
    cold = invoke(first, "setup", *cached)
    check = invoke(first, "check")
    reused = invoke(first, "setup", "--offline")
    assert cold["installed"] and not check["installed"] and not reused["installed"]
    assert cold["home"] == check["home"] == reused["home"]
    expected = (first / "active.json").read_bytes()
    moved = work / "Relocated crawler é"
    first.rename(moved)
    assert "new location" in invoke(moved, "check", succeeds=False)["errors"][0]
    invoke(moved, "setup", "--offline", succeeds=False)
    assert (moved / "active.json").read_bytes() == expected
    rebuilt = invoke(moved, "setup", *cached)
    assert rebuilt["installed"] and rebuilt["recovered_previous_profile"]
    assert (moved / json.loads(expected)["profile"]).is_dir()
    observations = [cold, check, reused, rebuilt]
    if args.download_browser:
        downloaded = invoke(work / "downloaded", "setup", *artifacts)
        assert downloaded["installed"] and downloaded["browser_launch"]["automation_disclosed"]
        observations.append(downloaded)
    assert all(row["runtime"] == cold["runtime"] and row["browser"] == cold["browser"] for row in observations)
    assert cold["browser_launch"]["automation_disclosed"] and rebuilt["browser_launch"]["automation_disclosed"]
    print(
        json.dumps(
            {
                "ok": True,
                "runtime": cold["runtime"],
                "browser": cold["browser"],
                "cold_offline_setup": True,
                "reused_profile": True,
                "relocation_recovered": True,
                "previous_profile_preserved": True,
                "official_browser_download_exercised": args.download_browser,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
