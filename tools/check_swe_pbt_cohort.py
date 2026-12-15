"""Check SWE-PBT task membership before pairing test generation and patch grading."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

# SHA-256 of sorted, unique, case-sensitive ASCII IDs, each followed by LF.
SELECTION = "786e644761c434173407e1e5ef55f5cb18ab1f8248f1286fa1ab4a82d7571116"
SPLITS = {
    "a6b0fd7c8c2969a0eef892e032250adcfa6d32362d395c246930e61b575ac9b9": "Verified",
    "6b9850decb64f71aaed19d394195eb254b666a4abe7f113365195b3e4de2b450": "Lite",
}
MAX_BYTES = 128 * 1024
IDENTITY = re.compile(r"[A-Za-z0-9._-]+__[A-Za-z0-9._-]+-[0-9]+")


def _members(path: Path) -> frozenset[str]:
    """Read an ID column without interpreting task or solution text."""
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or not raw.isascii():
        raise ValueError("Expected an ASCII instance ID list of at most 128 KiB")
    rows = raw.decode("ascii").replace("\r\n", "\n").removesuffix("\n").split("\n")
    for number, name in enumerate(rows, 1):
        if not IDENTITY.fullmatch(name):
            raise ValueError(f"Missing or invalid instance ID on line {number}")
    ids = frozenset(rows)
    if len(ids) != len(rows):
        raise ValueError("Duplicate instance ID")
    return ids


def _digest(ids: frozenset[str]) -> str:
    return hashlib.sha256("".join(name + "\n" for name in sorted(ids)).encode("ascii")).hexdigest()


def compare(selection: Path, generation: Path, grading: Path, *, plan: Path | None = None) -> dict[str, Any]:
    """Check that the planned tasks are available in the same known split at both stages.

    Parameters
    ----------
    selection : Path
        IBM's complete published instance list.
    generation : Path
        Full test split ID column for the generation environment.
    grading : Path
        Full test split ID column for the scoring environment.
    plan : Path, optional
        Explicitly selected nonempty subset. Defaults to the entire published list.

    Returns
    -------
    dict
        Coverage, errors and membership fingerprints. No task text or scores.
    """
    sources = {"selection": selection, "generation": generation, "grading": grading}
    if plan is not None:
        sources["plan"] = plan
    groups: dict[str, frozenset[str]] = {}
    errors: list[str] = []
    for label, path in sources.items():
        try:
            groups[label] = _members(path)
        except OSError:
            errors.append(f"{label} list could not be read")
        except ValueError as exc:
            errors.append(f"{label} list is invalid. {exc}")

    report: dict[str, Any] = {
        "schema_version": 1,
        "scope": "Instance ID membership only. Task contents, run eligibility and scores remain unverified.",
        "ok": False,
        "errors": errors,
    }
    if errors:
        return report
    hashes = {key: _digest(ids) for key, ids in groups.items()}
    original = groups["selection"]
    planned = groups.get("plan", original)
    if hashes["selection"] != SELECTION:
        errors.append("Selection differs from the pinned IBM instance list")
    if not planned <= original:
        errors.append("Plan includes tasks outside the published selection")

    stages = {}
    for stage in ("generation", "grading"):
        ids = groups[stage]
        split = SPLITS.get(hashes[stage])
        missing = planned - ids
        stages[stage] = {"split": split, "available": len(ids), "missing": len(missing)}
        if split is None:
            errors.append(f"Unrecognized {stage} split membership")
        if missing:
            errors.append(f"{stage} is missing {len(missing)} planned tasks")
    if groups["generation"] != groups["grading"]:
        errors.append("Generation and grading use different splits")

    common = planned & groups["generation"] & groups["grading"]
    report.update(
        ok=not errors,
        stages=stages,
        membership_sha256={**hashes, "plan": _digest(planned), "common": _digest(common)},
        selected=len(original),
        planned=len(planned),
        excluded=len(original - planned),
        common=len(common),
        scope_of_plan="full" if planned == original else "subset",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    """Declare one ID per line for each input."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", required=True, type=Path, help="Pinned IBM id_list.txt")
    parser.add_argument("--generation", required=True, type=Path, help="Complete generation split IDs")
    parser.add_argument("--grading", required=True, type=Path, help="Complete grading split IDs")
    parser.add_argument("--plan", type=Path, help="Optional predeclared subset of the selection")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable diagnostics")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Return one on any mismatch without reducing the plan to its intersection."""
    args = build_parser().parse_args(argv)
    result = compare(args.selection, args.generation, args.grading, plan=args.plan)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if "planned" in result:
            print(f"{result['common']} of {result['planned']} planned IDs present at both stages")
        for error in result["errors"]:
            print(error)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
