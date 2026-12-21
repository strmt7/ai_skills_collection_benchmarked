"""Compare three-step updates with an independent sparse mapping after every read."""

import itertools
import json
import runpy
import sys
from pathlib import Path


def main(example):
    api = runpy.run_path(str(example))
    flags = ({}, {"enabled": False}, {"enabled": True})
    labels = ({}, {"label": None}, {"label": ""}, {"label": "changed"})
    changes = [flag | label for flag, label in itertools.product(flags, labels)]
    traces = mismatches = checks = 0
    for initial in flags:
        for sequence in itertools.product(changes, repeat=3):
            traces += 1
            expected = {"firstIndex": 0, "lastIndex": 5, "label": "initial"} | initial
            current = api["load_json"](json.dumps(expected).encode())
            for change in sequence:
                expected.update(change)
                updated = api["apply_json"](current, json.dumps(change).encode())
                sparse = updated.model_dump_json(exclude_unset=True).encode()
                current = api["load_json"](sparse)
                if json.loads(sparse) != expected:
                    mismatches += 1
                if current.model_dump() != {"enabled": True} | expected:
                    raise ValueError("Full response diverged")
                checks += 1
    print(json.dumps({"sequences": traces, "updates": checks, "sparse_mismatches": mismatches}))
    return int(bool(mismatches))


if __name__ == "__main__":
    default = Path("included/improved/skills/pydantic-partial-updates/examples/bounds.py")
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else default))
