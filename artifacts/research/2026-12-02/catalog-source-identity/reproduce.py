"""Check catalog recovery after process exit at each publication step."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "tools"))
import _catalog_publication as publication  # noqa: E402

OUTPUTS = ("update.txt", "remove.txt", "new.txt", "directory")
OLD = {"update.txt": b"prior", "remove.txt": b"delete after commit", "directory/a.txt": b"old tree"}
NEW = {"update.txt": b"revised", "new.txt": b"create after commit", "directory/b.txt": b"new tree"}
UNRELATED = b"unrelated file"
CRASH_EXIT = 47


def write_files(root, files):
    for name, value in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)


def child(root, cut):
    write_files(root, {**OLD, "unrelated.txt": UNRELATED})
    transaction, journal = publication.prepare(root, OUTPUTS, lambda generated: write_files(generated, NEW))
    events = []
    rename, replace_text, unlink = Path.rename, publication._replace_text, Path.unlink

    def record(event):
        events.append(event)
        if len(events) == cut:
            (root / "events.json").write_text(json.dumps(events))
            os._exit(CRASH_EXIT)

    def after_rename(path, dest):
        moved = rename(path, dest)
        if path.is_relative_to(transaction / "generated"):
            record("install " + path.relative_to(transaction / "generated").as_posix())
        else:
            record("back up " + path.relative_to(root).as_posix())
        return moved

    def after_replace(temp, target, text):
        replace_text(temp, target, text)
        if target.name == "publication.lock":
            record("publish pointer")
        elif target.name == "journal.json":
            value = json.loads(text)
            if value["status"] != "publishing" or not value["operations"]:
                record("journal " + value["status"])
            else:
                operation = value["operations"][-1]
                state = "installed" if operation["installed"] else "backed up" if operation["backed_up"] else "intent"
                record("journal " + state + " " + operation["path"])

    def after_unlink(path, *args, **kwargs):
        unlink(path, *args, **kwargs)
        if path.name == "publication.lock":
            record("clear pointer")

    Path.rename = after_rename
    publication._replace_text = after_replace
    Path.unlink = after_unlink
    publication.publish(root, transaction, journal)
    (root / "events.json").write_text(json.dumps(events))


def run_cut(root, cut, expected, code):
    root.mkdir()
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "child", str(root), str(cut)],
        timeout=20,
        cwd=REPO,
        capture_output=True,
        check=False,
    )
    assert result.returncode == code, (result.returncode, result.stderr.decode())
    events = json.loads((root / "events.json").read_bytes())
    recovery = publication.recover(root, OUTPUTS)
    visible = {}
    for name in OUTPUTS:
        path = root / name
        if path.is_dir():
            visible.update(
                {
                    member.relative_to(root).as_posix(): member.read_bytes()
                    for member in path.rglob("*")
                    if member.is_file()
                }
            )
        elif path.is_file():
            visible[name] = path.read_bytes()
    assert visible == expected, (cut, events[-1], visible)
    assert (root / "unrelated.txt").read_bytes() == UNRELATED
    assert publication.recover(root, OUTPUTS)["status"] == "none"
    return events, recovery["status"]


def measure(report: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="publication-cut-", dir=report.parent) as temp:
        root = Path(temp)
        sequence, status = run_cut(root / "complete", 0, NEW, 0)
        assert status == "none"
        result = []
        sealed = sequence.index("journal published")
        for index, event in enumerate(sequence):
            committed = index >= sealed
            observed, status = run_cut(root / str(index + 1), index + 1, NEW if committed else OLD, CRASH_EXIT)
            assert observed == sequence[: index + 1]
            expected_status = "published" if committed else "rolled_back"
            if event == "clear pointer":
                expected_status = "none"
            assert status == expected_status
            result.append(
                {"cut_after": event, "recovery_status": status, "visible": "committed" if committed else "original"}
            )
    return {"process_exit": CRASH_EXIT, "native_platform": sys.platform, "cases": result}


def main() -> int:
    if len(sys.argv) == 4 and sys.argv[1] == "child":
        child(Path(sys.argv[2]), int(sys.argv[3]))
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New JSON result in an existing scratch directory")
    report = parser.parse_args().output.resolve()
    if report.exists():
        raise FileExistsError(report)
    result = measure(report)
    with report.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(result['cases'])} process exits")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
