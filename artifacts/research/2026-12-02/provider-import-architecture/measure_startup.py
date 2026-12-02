import json
import statistics
import subprocess
import sys
from pathlib import Path


before, after = (Path(value).resolve(strict=True) for value in sys.argv[1:])
python = sys.executable
worker = """
import json, resource, subprocess, sys, time
start = time.perf_counter_ns()
result = subprocess.run([sys.executable, '-B', sys.argv[1], '--help'], capture_output=True, timeout=10)
assert result.returncode == 0
print(json.dumps({'elapsed_ns': time.perf_counter_ns() - start, 'peak_rss_kib': resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}))
"""

for arguments in (["--help"], []):
    original, candidate = (
        subprocess.run([python, "-B", path, *arguments], capture_output=True, check=False, timeout=10)
        for path in (before, after)
    )
    assert (original.returncode, original.stdout, original.stderr) == (
        candidate.returncode,
        candidate.stdout,
        candidate.stderr,
    )

results = {"before": [], "after": []}
paths = {"before": before, "after": after}
for iteration in range(9):
    order = ("before", "after") if iteration % 2 == 0 else ("after", "before")
    for label in order:
        result = subprocess.check_output([python, "-I", "-B", "-c", worker, paths[label]], timeout=15)
        results[label].append(json.loads(result))

summary = {"samples_per_variant": 9, "help_output_matches": True, "missing_argument_output_matches": True}
for label, path in paths.items():
    result = subprocess.run([python, "-B", "-X", "importtime", path, "--help"], capture_output=True, check=True, timeout=10)
    imports = [line.rsplit("|", 1)[-1].strip() for line in result.stderr.decode().splitlines() if line.startswith("import time:")][1:]
    times = results[label]
    summary[label] = {
        "import_events": len(imports),
        "median_wall_time_ms": round(statistics.median(sample["elapsed_ns"] for sample in times) / 1e6, 2),
        "median_peak_rss_kib": statistics.median(sample["peak_rss_kib"] for sample in times),
        "cocoindex_setup_imported": "setup_cocoindex_linux" in imports,
        "windows_launcher_imported": "_windows_owned_python" in imports,
    }
print(json.dumps(summary, indent=2))
