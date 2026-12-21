"""Check the frozen four-task comparison independently of the summary's grouping logic."""

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path("artifacts/research")
followup = root / "2026-12-15/testgeneval-intact-files"
report = json.loads(
    subprocess.check_output(
        [sys.executable, "-B", "tools/validate_intact_test_runs.py", "--check", "--summary"], timeout=60
    )
)
assert report["ok"] and not report["comparison"]["conflicts"]
records = []
with zipfile.ZipFile(followup / "native.zip") as archive:
    for slot in json.loads((followup / "schedule.json").read_bytes())["schedule"]:
        study = root / "2026-12-14" / slot["study"]
        block = json.loads((study / "observations.json").read_bytes())["blocks"][slot["case"] - 1]
        assert block["task"] == slot["task"]
        with zipfile.ZipFile(study / "native-evidence.zip") as source:
            message = json.loads(source.read(f"case-{slot['case']}/{slot['arm']}/response.json"))["message"]["content"]
        draft = message.replace("```python", "```").split("```")[1].encode()
        assert hashlib.sha256(draft).hexdigest() == slot["draft_sha256"]
        try:
            compile(draft, "<archived draft>", "exec")
        except SyntaxError:
            valid = False
        else:
            valid = True
        native = block["attempts"][slot["arm"]]["native"]
        raw = json.loads(archive.read(f"case-{slot['case']}/{slot['name']}/record.json"))
        assert raw["process"]["exit_code"] in (1, 2)
        assert not native["unfiltered_tests_passed"]
        records.append((draft, native["tests_passed"], valid))
assert len({r[0] for r in records}) == len(set(records))
for key, rows in [("attempts", records), ("distinct", set(records))]:
    rebuilt = sum(r[1] for r in rows)
    assert report["comparison"][key] == dict(
        total=len(rows),
        unfiltered_pass=0,
        intact_pass=0,
        rebuilt_pass=rebuilt,
        rebuilt_pass_intact_fail=rebuilt,
        rebuilt_pass_uncompilable=sum(r[1] and not r[2] for r in rows),
    )
print(json.dumps(report["comparison"], sort_keys=True))
