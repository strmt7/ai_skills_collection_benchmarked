"""Compare portable preflight artifacts without installing the packaging environment."""

import argparse
import json
import re
from pathlib import Path

LAYOUTS = ("direct", "inline", "library")
HOSTS = ("Linux", "Windows")


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate preflight field")
    return fields


def _read(path: Path, tree: str, mode: str) -> dict[str, object]:
    report = json.loads(path.read_bytes(), object_pairs_hook=_unique)
    expected = {
        "scope": "maintained_layout",
        "collection_tree": tree,
        "layout": "library" if mode == "library" else "direct",
        "linux_cocoindex": mode == "library",
    }
    if mode == "inline":
        expected["inline"] = True
    counts = {"skills", "files", "checkout_targets", "preview_uncompressed_bytes", "uncompressed_bytes"}
    if not isinstance(report, dict) or report.keys() != expected.keys() | counts | {
        "manifest_sha256",
        "checkout_only_ids",
    }:
        raise ValueError("unexpected preflight fields")
    excluded = report["checkout_only_ids"]
    if not isinstance(excluded, list) or not all(isinstance(item, str) and item for item in excluded):
        raise ValueError("invalid checkout-only IDs")
    if len(set(excluded)) != len(excluded):
        raise ValueError("duplicate checkout-only ID")
    for key, value in expected.items():
        if type(report[key]) is not type(value) or report[key] != value:
            raise ValueError(f"incorrect {key}")
    for key in sorted(counts):
        if type(report[key]) is not int or report[key] < (0 if key == "checkout_targets" else 1):
            raise ValueError(f"invalid {key}")
    digest = report["manifest_sha256"]
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("invalid manifest digest")
    return report


def compare(directory: Path, tree: str) -> list[str]:
    """Require both hosts to agree on every field for each requested rendering."""
    if not re.fullmatch("[0-9a-f]{40}", tree):
        return ["expected a full Git tree ID"]
    errors = []
    seen: set[tuple[str, object]] = set()
    for mode in LAYOUTS:
        reports = []
        for host in HOSTS:
            path = directory / f"layouts-{host}" / f"{mode}.json"
            try:
                report = _read(path, tree, mode)
                identity = host, report["manifest_sha256"]
                if identity in seen:
                    errors.append(f"{host}/{mode}: repeated manifest digest across layouts")
                seen.add(identity)
                reports.append(report)
            except (OSError, ValueError) as error:
                errors.append(f"{host}/{mode}: {error}")
        if len(reports) == 2:
            left, right = reports
            for key in sorted(left):
                if left[key] != right[key]:
                    errors.append(f"{mode}/{key}: Linux={left[key]} Windows={right[key]}")
    return errors


def build_parser() -> argparse.ArgumentParser:
    """Build the cross-host comparison CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Return a failing status for incomplete or inconsistent evidence."""
    args = build_parser().parse_args(argv)
    errors = compare(args.directory, args.tree)
    if args.json:
        print(json.dumps({"collection_tree": args.tree, "ok": not errors, "errors": errors}))
    else:
        print("\n".join(errors) or "All portable previews match.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
