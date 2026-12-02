"""Verify an installed Linux Crawl4AI profile with the qualified wheel and browser files."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import crawl4ai_runtime
import verify_crawl4ai_wheel
from check_crawl4ai_contracts import model_controls


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", required=True, type=Path)
    parser.add_argument("--wheel", required=True, type=Path)
    args = parser.parse_args()
    home = args.home.resolve(strict=True)
    pin, requirements = verify_crawl4ai_wheel.verify_wheel(ROOT, args.wheel, linux_x86_64=True)
    assert (home / "admission/requirements.txt").read_bytes() == requirements
    runtime = crawl4ai_runtime.check_runtime(home, linux_x86_64=True)
    browser = crawl4ai_runtime.check_browser(home, linux_x86_64=True)
    controls = []

    def check(name, operation):
        operation()
        controls.append(name)

    capability = model_controls(check)
    assert len(controls) == 6
    print(
        json.dumps(
            {
                "provider_version": pin["version"],
                "wheel_sha256": pin["qualified_wheel_sha256"],
                "runtime_lock_sha256": hashlib.sha256(requirements).hexdigest(),
                "runtime": runtime,
                "browser": browser,
                "native_result_controls": controls,
                "native_result_schema_capability": capability,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
