"""Exercise job selection and missing producers without executing any CI jobs."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def simulate(cli: Path, work: Path, event: str, mode: str):
    """Use a temporary project and synthetic event, with no personal Git or runner settings."""
    return subprocess.run(
        [str(cli), "--no-color", "--" + mode, "--variable", f"CI_PIPELINE_SOURCE={event}"],
        cwd=work,
        env={"PATH": os.environ["PATH"], "HOME": str(work), "GIT_CONFIG_NOSYSTEM": "1", "LANG": "C.UTF-8"},
        capture_output=True,
        encoding="utf-8",
        timeout=20,
        check=False,
    )


def compare(cli: Path, example: str) -> list[dict]:
    """Exercise the example and a deliberately broken dependency in both event contexts."""
    marker = "      optional: true\n"
    if example.count(marker) != 1:
        raise ValueError("Expected one conditional dependency")
    results = []
    for optional in (False, True):
        for event in ("merge_request_event", "schedule"):
            with tempfile.TemporaryDirectory() as raw:
                work = Path(raw)
                config = example if optional else example.replace(marker, "")
                (work / ".gitlab-ci.yml").write_text(config, encoding="utf-8")
                listing = simulate(cli, work, event, "list-json")
                verdict = simulate(cli, work, event, "validate-dependency-chain")
            # The pinned simulator warns before printing JSON for a synthetic event.
            listing.check_returncode()
            jobs = json.loads(listing.stdout[listing.stdout.index("[\n") :])
            scheduled = event == "schedule"
            expected = {
                "build_package": "on_success",
                "verify": "on_success",
                "report": "on_success",
                "extended": "on_success" if scheduled else "never",
            }
            if len(jobs) != len(expected) or {job["name"]: job["when"] for job in jobs} != expected:
                raise ValueError("Unexpected job selection")
            report = next(job for job in jobs if job["name"] == "report")
            if report["needs"] != [
                {"job": "build_package", "artifacts": True, "optional": False},
                {"job": "verify", "artifacts": False, "optional": False},
                {"job": "extended", "artifacts": False, "optional": optional},
            ]:
                raise ValueError("Producer or artifact selection differs")
            invalid = not scheduled and not optional
            if verdict.returncode != int(invalid):
                raise ValueError("Unexpected dependency verdict")
            if invalid:
                if "extended is when:never, but its needed by report" not in verdict.stderr:
                    raise ValueError("Failure did not identify the absent producer")
            elif "All job dependencies are valid" not in verdict.stdout:
                raise ValueError("Missing validation result")
            results.append(
                {
                    "event": event,
                    "optional": optional,
                    "extended": expected["extended"],
                    "validation_exit": verdict.returncode,
                }
            )
    return results


if __name__ == "__main__":
    executable, sample = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
    print(json.dumps(compare(executable, sample.read_text(encoding="utf-8")), indent=2))
