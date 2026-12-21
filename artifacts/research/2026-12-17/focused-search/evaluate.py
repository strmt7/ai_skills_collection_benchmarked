"""Run from the study directory with two verified, extracted library roots."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def query(root, task, *options):
    command = [sys.executable, "-I", "-B", str(root / "library/find"), "--task", task, "--explain", *options]
    raw = subprocess.check_output(command, timeout=20)
    return json.loads(raw)


def names(result):
    return [row["entrypoint"].split("/")[2] for row in result["matches"]]


def main():
    old, new = map(Path, sys.argv[1:])
    cases = Path(__file__).with_name("cases.tsv").read_bytes()
    assert hashlib.sha256(cases).hexdigest() == "0721feaaf90f70eab8a5ceb05383987caaf74cd201e1e5f24b55699a1ba3d235"
    rows = []
    for line in cases.decode().splitlines():
        target, task = line.split("\t")
        default = query(new, task)
        assert default == query(old, task)
        filtered = query(new, task, "--focused")
        for match in filtered["matches"]:
            scope, body, missing = (match["overlap"][k] for k in ("scope", "instructions_only", "missing"))
            assert scope and scope + body > missing
        rows.append(dict(target=target, default=names(default), focused=names(filtered)))
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
