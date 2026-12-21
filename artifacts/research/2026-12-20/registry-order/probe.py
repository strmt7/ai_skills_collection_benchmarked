"""Exercise both CLI modes without replacing the registry loader or the artifact reader."""

import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile


def main():
    sys.path.insert(0, str(Path("tools").resolve()))
    import run_static_benchmarks as runner
    from unittest.mock import patch

    observed = {}
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        data = root / "data"
        data.mkdir()
        for name in ("skills_catalog", "benchmark_scenarios", "benchmark_tracks", "benchmark_assignments"):
            shutil.copyfile(Path("data") / (name + ".json"), data / (name + ".json"))
        trap = root / "artifacts" / "benchmark-runs"
        trap.parent.mkdir()
        trap.write_bytes(b"not a directory")
        scenarios = data / "benchmark_scenarios.json"
        with patch.object(runner, "ROOT", root):
            for state in ("valid", "invalid", "missing"):
                if state == "invalid":
                    rows = json.loads(scenarios.read_bytes())
                    rows[0]["input_selector"] = {}
                    scenarios.write_text(json.dumps(rows), encoding="utf-8")
                if state == "missing":
                    scenarios.unlink()
                before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
                expected = {
                    "valid": "artifacts/benchmark-runs must be a directory",
                    "invalid": "input_selector",
                    "missing": "benchmark_scenarios.json",
                }[state]
                for args in ([], ["--check"]):
                    out, err = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                        code = runner.main(args)
                    if code != 1 or out.getvalue() or expected not in err.getvalue():
                        raise RuntimeError((state, args, code, out.getvalue(), err.getvalue()))
                    if state != "valid" and "must be a directory" in err.getvalue():
                        raise RuntimeError("artifact reader reached before validation")
                    if before != {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}:
                        raise RuntimeError("unexpected write")
                    observed[state + ("_check" if args else "_generate")] = expected
    print(json.dumps(observed))


if __name__ == "__main__":
    main()
