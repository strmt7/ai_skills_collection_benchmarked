"""Recompute both layout comparisons from frozen, path-free reports."""

import hashlib
import json
from pathlib import Path

DIGEST = "24c7922b9d252683e666906bc6f95c236618f48687e4ba1ff255b0e2bf9a7362"


def verify(folder):
    raw = (folder / "reports.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("The captured report set changed")
    data = json.loads(raw)
    plan = data["experiment"]
    rows = []
    neutral = set()
    for count in (1, 4, 8, 48):
        key = str(count)
        report = data["reports"][key]
        if report["tree"] != plan["tree"] or report["skills"] != count or not report["ok"]:
            raise ValueError(f"Unexpected comparison for {count} skills")
        measurements = []
        for mode in ("direct", "library"):
            layout = report["layouts"][mode]
            sizes = layout["message_bytes"]
            neutral.update((sizes["neutral"], sizes["restored"]))
            listing = sizes["visible"] - sizes["neutral"]
            project = sizes["documented"] - sizes["neutral"]
            if listing != layout["listing_bytes"] or project != layout["listing_with_project_bytes"]:
                raise ValueError(f"Incorrect {mode} listing increment")
            measurements.append((listing, project))
        (direct, direct_project), (library, library_project) = measurements
        saved = direct_project - library_project
        if (
            direct - library != report["neutral_bytes_saved_by_library"]
            or saved != report["bytes_saved_with_project_by_library"]
        ):
            raise ValueError(f"Incorrect savings for {count} skills")
        rows.append(f"| {count} | {direct} | {library} | {direct_project} | {library_project} | {saved:+d} |")
    lines = (folder / "README.md").read_text(encoding="utf-8").splitlines()
    if neutral != {27533} or rows != [line for line in lines if line.startswith("| ") and line[2:3].isdigit()]:
        raise ValueError("Neutral size or documented table differs")
    return rows


if __name__ == "__main__":
    print("\n".join(verify(Path(__file__).parent)))
