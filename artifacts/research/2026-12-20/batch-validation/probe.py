"""Count registry and artifact decoding calls for an offline validation batch."""

import json
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path("tools").resolve()))
import check_benchmark_artifact as checker


def observe(module):
    root = Path.cwd()
    reads = Counter()
    original = module.load_json

    def counted(path):
        reads[path.name] += 1
        return original(path)

    with patch.object(module, "load_json", counted):
        total, failed, errors = module._validate_all(
            root / "artifacts/benchmark-runs", root / "data/skills_catalog.json", root / "data/benchmark_scenarios.json"
        )
    assert total and not failed and not errors, errors
    return dict(
        records=total,
        catalog_reads=reads["skills_catalog.json"],
        scenario_reads=reads["benchmark_scenarios.json"],
        record_reads=reads["artifact.json"],
    )


if __name__ == "__main__":
    print(json.dumps(observe(checker)))
