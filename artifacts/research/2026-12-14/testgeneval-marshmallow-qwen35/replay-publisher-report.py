"""Recompute the recorded development pilot using the publisher's log parser."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publisher", type=Path, required=True, help="Checkout of the pinned TestGenEval source")
    return parser


def read_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path.name}")
    return value


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def replay(evidence: Path, publisher: Path) -> list[dict[str, Any]]:
    # Import only the three verified files. A separate copy avoids incidental
    # imports from a different checkout or developer package path.
    sources = read_object(evidence / "publisher-parser-sources.json")
    pilot = read_object(evidence / "pilot-results.json")
    measured = [row for row in pilot["conditions"] if row["scoring_status"] == "measured"]
    rows = []
    with tempfile.TemporaryDirectory(prefix="testgeneval-replay-") as directory:
        workspace = Path(directory)
        package = workspace / "swebench_docker"
        package.mkdir()
        for name in ("__init__.py", "constants.py", "swebench_utils.py"):
            relative = "swebench_docker/" + name
            raw = (publisher / relative).read_bytes()
            if sha256(raw) != sources["files"][relative]["sha256"]:
                raise ValueError(f"Publisher parser source differs: {name}")
            (package / name).write_bytes(raw)
        sys.path.insert(0, str(workspace))
        try:
            from swebench_docker.swebench_utils import get_eval_report, get_logs_eval

            with zipfile.ZipFile(evidence / "native-logs.zip") as archive:
                names = archive.namelist()
                expected = {"calibration.eval.log", *(f"{entry['condition']}.eval.log" for entry in measured)}
                if len(names) != len(expected) or set(names) != expected:
                    raise ValueError("The native log roster differs from the measured conditions")
                admission = read_object(evidence / "trial-admission.json")
                calibration = archive.getinfo("calibration.eval.log")
                if calibration.file_size > 2 * 1024**2:
                    raise ValueError("Calibration log exceeds the recorded size limit")
                if sha256(archive.read(calibration)) != admission["native_control_log_sha256"]:
                    raise ValueError("Calibration log digest differs")
                for entry in measured:
                    condition = entry["condition"]
                    if condition not in {"B0", "BK", "BC"}:
                        raise ValueError("Unexpected frozen trial condition")
                    name = f"{condition}.eval.log"
                    if archive.getinfo(name).file_size > 2 * 1024**2:
                        raise ValueError(f"Evaluation log exceeds the recorded size limit: {condition}")
                    raw = archive.read(name)
                    if sha256(raw) != entry["native_receipt"]["log_sha256"]:
                        raise ValueError(f"Evaluation log digest differs: {condition}")
                    log = workspace / name
                    log.write_bytes(raw)
                    parsed = get_logs_eval(log.as_posix())
                    if set(parsed) != {"full"} or {len(values) for values in parsed["full"].values()} != {1}:
                        raise ValueError(f"Expected one full-generation attempt: {condition}")
                    row = {key: values[0] for key, values in parsed["full"].items()}
                    report = get_eval_report(parsed, {"task": {"baseline_covs": {}}}, "task")
                    if row != entry["native_score"] or report != entry["original_summary"]:
                        raise ValueError(f"Publisher score differs: {condition}")
                    rows.append({"condition": condition, **row})
        finally:
            sys.path.remove(str(workspace))
    return rows


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    evidence = Path(__file__).resolve().parent
    scores = replay(evidence, args.publisher.resolve(strict=True))
    print(json.dumps({"measured_conditions": len(scores), "rows": scores}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
