"""Compare first hits and complete label coverage on the frozen SkillRet training panel."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "artifacts/research/2026-12-20/retrieval-depth/hits.tsv"
DIGEST = "cbe55a0d4c7741d548772449fcb4389db68d2c6435e2d176e826f47c6f1f6d0c"
CHART = ROOT / "docs/retrieval-depth.svg"


def coverage(raw: bytes) -> list[dict[str, int]]:
    """Count paired outcomes by label count without exposing individual requests."""
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("SkillRet training panel differs from the reviewed snapshot")
    groups: dict[int, list[tuple[str, str]]] = {}
    for line in raw.decode("ascii").splitlines()[1:]:
        _, count, summary, full = line.split("\t")
        groups.setdefault(int(count), []).append((summary, full))
    rows = []
    for labels, pairs in sorted(groups.items()):
        first_page = [full[:3].count("1") for _, full in pairs]
        for depth in range(1, 10):
            hits = [(a[:depth].count("1"), b[:depth].count("1")) for a, b in pairs]
            rows.append(
                {
                    "labels": labels,
                    "depth": depth,
                    "requests": len(pairs),
                    "any": sum(b > 0 for _, b in hits),
                    "complete": sum(b == labels for _, b in hits),
                    "first_hit_after_three": sum(
                        before == 0 < after for before, (_, after) in zip(first_page, hits, strict=True)
                    ),
                    "partial_at_three_now_complete": sum(
                        0 < before < labels == after for before, (_, after) in zip(first_page, hits, strict=True)
                    ),
                    "summary_any": sum(a > 0 for a, _ in hits),
                    "summary_complete": sum(a == labels for a, _ in hits),
                    "full_only_complete": sum(a < labels == b for a, b in hits),
                    "summary_only_complete": sum(b < labels == a for a, b in hits),
                    # Equal counts need not represent the same skill IDs.
                    "more_labels": sum(b > a for a, b in hits),
                    "fewer_labels": sum(b < a for a, b in hits),
                    "same_count": sum(b == a for a, b in hits),
                    "labels_gained": sum(b - a for a, b in hits if b > a),
                    "labels_lost": sum(a - b for a, b in hits if a > b),
                    "partial_gains": sum(0 < a < b < labels for a, b in hits),
                    "partial_losses": sum(0 < b < a < labels for a, b in hits),
                }
            )
    return rows


def chart(rows: list[dict[str, int]]) -> bytes:
    """Render fixed-scale bars and exact counts for the three default-sized pages."""
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="544" '
        'viewBox="0 0 840 544" role="img" aria-labelledby="title description">',
        '<title id="title">SkillRet training requests by number of labeled skills</title>',
        '<desc id="description">Each row counts requests with at least one match and with all labels found. '
        "The dark segment shows complete coverage within the longer any-match bar.</desc>",
        '<rect width="840" height="544" fill="#ffffff"/>',
        '<g font-family="DejaVu Sans, sans-serif" fill="#132f45" font-size="15">',
        '<text x="24" y="36" font-weight="bold" font-size="23">How often did search find every labeled skill?</text>',
        '<text x="24" y="64">4,096 SkillRet training requests · Names, descriptions and instructions</text>',
        '<path d="M24 80H816" stroke="#bfd1db"/>',
        '<text x="24" y="109">Labeled skills</text>',
        '<text x="170" y="109">Top</text>',
        '<text x="233" y="109">0%</text><text x="610" y="109" text-anchor="end">100%</text>',
        '<rect x="644" y="96" width="13" height="13" fill="#86c7d7"/><text x="663" y="109">Any</text>',
        '<rect x="741" y="96" width="13" height="13" fill="#114c6b"/><text x="760" y="109">All</text>',
    ]
    y = 145
    for row in rows:
        k = row["depth"]
        if k not in (3, 6, 9):
            continue
        n = row["requests"]
        if k == 3:
            lines.append(f'<text x="24" y="{y + 17}" font-weight="bold">{row["labels"]}</text>')
            lines.append(f'<text x="24" y="{y + 40}" font-size="13">{n:,} requests</text>')
        lines.append(f'<text x="200" y="{y}" text-anchor="end">{k}</text>')
        lines.append(f'<rect x="233" y="{y - 15}" width="377" height="18" fill="#edf2f5"/>')
        for metric, color, x in (("any", "#86c7d7", 697), ("complete", "#114c6b", 794)):
            count = row[metric]
            width = 377 * count / n
            lines.append(f'<rect x="233" y="{y - 15}" width="{width:.2f}" height="18" fill="{color}"/>')
            lines.append(f'<text x="{x}" y="{y}" text-anchor="end">{count:,}</text>')
        y += 36
        if k == 9:
            lines.append(f'<path d="M24 {y - 14}H816" stroke="#bfd1db"/>')
            y += 16
    lines.extend(
        [
            '<text x="24" y="521" font-size="14">Bar lengths use the request count in each group. Counts measure retrieval only.</text>',
            "</g></svg>",
        ]
    )
    return ("\n".join(lines) + "\n").encode()


def build_parser() -> argparse.ArgumentParser:
    """Create the read-only report and explicit chart generation options."""
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--check", action="store_true", help="Verify the committed chart without writing")
    operation.add_argument("--write", action="store_true", help="Regenerate the chart from the reviewed panel")
    parser.add_argument("--json", action="store_true", help="Report both rankings at depths one through nine")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Report label coverage and return a nonzero status on evidence or chart drift."""
    args = build_parser().parse_args(argv)
    try:
        rows = coverage(PANEL.read_bytes())
        if args.write:
            CHART.write_bytes(chart(rows))
        if args.check and CHART.read_bytes() != chart(rows):
            raise ValueError("Retrieval chart differs from the reviewed panel")
    except (OSError, ValueError) as error:
        message = str(error) if isinstance(error, ValueError) else "Cannot read the panel or access the retrieval chart"
        if args.json:
            print(json.dumps({"ok": False, "errors": [message]}))
        else:
            print(message, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"ok": True, "errors": [], "panel_sha256": DIGEST, "rows": rows}, indent=2))
    else:
        print("More, fewer and tied compare label counts against names and descriptions alone.")
        print("SkillRet training (full instructions)\nlabels | top | requests | any | all | more | fewer | tied")
        fields = ("labels", "depth", "requests", "any", "complete", "more_labels", "fewer_labels", "same_count")
        for row in rows:
            if row["depth"] in (3, 6, 9):
                print(" | ".join(str(row[key]) for key in fields))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
