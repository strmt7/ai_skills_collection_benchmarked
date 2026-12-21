"""Replay archived evidence and try removing failed checks in disposable copies."""

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path("tools").resolve()))
from check_benchmark_artifact import validate_artifact

counts = dict(provenance=0, runtime=0, rejected_omissions=0, rejected_metric_changes=0)
for source in sorted(Path("artifacts/benchmark-runs").rglob("artifact.json")):
    record = json.loads(source.read_bytes())
    original = validate_artifact(source)
    assert original["verdict"] == "artifact_complete", original
    if record["artifact_kind"] == "provenance_check":
        counts["provenance"] += 1
        continue
    counts["runtime"] += 1
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shutil.copytree(source.parent, folder, dirs_exist_ok=True)
        path = folder / source.name
        output = folder / record["outputs"]["path"]
        result = json.loads(output.read_bytes())
        record["metrics"]["benchmark_verdict"] = "passed"
        path.write_bytes(json.dumps(record).encode())
        invalid = validate_artifact(path)
        assert any("metrics differ" in e for e in invalid["errors"]), invalid
        counts["rejected_metric_changes"] += 1
        checks = [c for c in result["outputs"]["checks"] if c["passed"]]
        assert checks and len(checks) < len(result["outputs"]["checks"])
        result["outputs"].update(checks=checks, blocking_failures=[], benchmark_verdict="passed", score_percent=100.0)
        result["metrics"].update(
            checks_passed=len(checks),
            checks_total=len(checks),
            blocking_failure_count=0,
            benchmark_verdict="passed",
            score_percent=100.0,
        )
        record["metrics"] = result["metrics"]
        payload = json.dumps(result).encode()
        record["outputs"]["result_sha256"] = hashlib.sha256(payload).hexdigest()
        output.write_bytes(payload)
        path.write_bytes(json.dumps(record).encode())
        invalid = validate_artifact(path)
        assert (
            invalid["verdict"] == "artifact_incomplete"
            and len(invalid["errors"]) == 1
            and "readiness checklist differs" in invalid["errors"][0]
        ), invalid
        counts["rejected_omissions"] += 1
print(json.dumps(counts))
