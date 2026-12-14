"""Replay a guidance study using the pinned TestGenEval prediction and scoring functions."""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
import sys
import tempfile
from pathlib import Path

PARSER = {
    "__init__.py": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "constants.py": "38602597875f9d36f858b7b3be5e41162fdfc7bbfbb3c770a237b0eb9380846a",
    "swebench_utils.py": "51ecdb04c1846e631285e0c40a028f6a339f10198438ca06b4af235bc0bb8269",
}
PREVIOUS = "b013957eb234687dbaecbe46fd430404e96e246cffae030e5a9bdb8d6838143f"
LICENSE = "3711f963c05d0be80d53e5923308a6dee31b203da23435c9cfb7c7b6e4dd5e19"


def pinned(path: Path, sha: str) -> bytes:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError(f"Unexpected source bytes in {path.name}")
    return raw


def replay(study: Path, publisher: Path, workspace: Path) -> int:
    import validate_testgeneval_guidance as audit

    audit.check_study(study)
    manifest = audit.decode((study / "manifest.json").read_bytes())
    report = audit.decode((study / "observations.json").read_bytes())
    payload = audit.evidence(study, manifest)
    previous = study.parent / audit.STUDIES[0] / "replay.py"
    pinned(previous, PREVIOUS)
    helpers = runpy.run_path(str(previous))
    pinned(publisher / "LICENSE", LICENSE)
    prompt = (publisher / "inference/configs/instruct_prompt.py").read_bytes()
    parser = helpers["original_parser"](prompt)
    package = workspace / "swebench_docker"
    package.mkdir()
    audit.same(manifest["publisher_parser"], PARSER, "publisher source")
    for filename, sha in PARSER.items():
        (package / filename).write_bytes(pinned(publisher / package.name / filename, sha))
    sys.path.insert(0, str(workspace))
    try:
        from swebench_docker.swebench_utils import get_eval_report, get_logs_eval

        observed = 0
        for project, block in zip(audit.FRAME, report["blocks"], strict=True):
            directory = block["directory"]
            requests = audit.frozen_requests(study, manifest, directory, project)
            for label in block["order"]:
                row = block["attempts"][label]
                prefix = f"{directory}/{label}"
                helpers["verify_row"](row, prefix, requests[label], payload, parser, get_logs_eval, workspace)
                if row["native"] is None:
                    continue
                parsed = get_logs_eval((workspace / "publisher.eval.log").as_posix())
                summary = get_eval_report(parsed, {"task": {"baseline_covs": {}}}, "task")
                audit.same(row["publisher_summary"], summary, f"{prefix} publisher summary")
                observed += 1
        return observed
    finally:
        sys.path.remove(str(workspace))


def main() -> int:
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--publisher", type=Path, required=True)
    args = arguments.parse_args()
    if not sys.flags.isolated:
        arguments.error("Run with python -I -B in a fresh process")
    study = Path(__file__).resolve().parent
    sys.path.insert(0, str(study.parents[3] / "tools"))
    with tempfile.TemporaryDirectory(prefix="guidance-replay-") as directory:
        count = replay(study, args.publisher.resolve(strict=True), Path(directory))
    print(json.dumps({"study": study.name, "native_replayed": count}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
