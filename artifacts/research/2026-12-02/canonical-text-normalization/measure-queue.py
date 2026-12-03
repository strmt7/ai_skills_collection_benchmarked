"""Measure the existing bounded research lookup with both normalizer versions."""

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

ENTRYPOINT = """
import sys
from pathlib import Path
import build_catalog
import manage_improvement_ledger
assert Path(build_catalog.__file__).resolve().parent == Path(sys.argv[1]).resolve()
raise SystemExit(manage_improvement_ledger.main(sys.argv[2:]))
"""


def measure(source: Path, repository: Path) -> tuple[float, bytes]:
    environment = {**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (source, repository / "tools")))}
    command = [sys.executable, "-B", "-c", ENTRYPOINT, str(source), "--list-open", "research", "--limit", "3"]
    started = time.perf_counter()
    result = subprocess.run(command, cwd=repository, env=environment, capture_output=True, check=True, timeout=30)
    elapsed = time.perf_counter() - started
    assert not result.stderr
    return elapsed, result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=9)
    args = parser.parse_args()
    if args.samples < 3:
        parser.error("--samples must be at least three")
    repository = Path.cwd()
    sources = {"baseline": args.baseline.resolve(), "candidate": args.candidate.resolve()}
    _, expected = measure(sources["baseline"], repository)
    _, warm = measure(sources["candidate"], repository)
    assert warm == expected
    durations = {name: [] for name in sources}
    for index in range(args.samples):
        order = tuple(sources) if index % 2 == 0 else tuple(reversed(sources))
        for name in order:
            elapsed, output = measure(sources[name], repository)
            assert output == expected
            durations[name].append(elapsed)
    print(
        json.dumps(
            {
                "samples_per_implementation": args.samples,
                "median_seconds": {name: round(statistics.median(values), 6) for name, values in durations.items()},
                "sample_seconds": {name: [round(value, 6) for value in values] for name, values in durations.items()},
                "queue_output_sha256": hashlib.sha256(expected).hexdigest(),
                "queue_output_bytes": len(expected),
                "python": sys.version.split()[0],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
