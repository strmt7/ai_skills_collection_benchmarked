"""Shared classification of static findings for a single source mirror."""

from __future__ import annotations

from typing import Any

# Highest severity first. The first nonempty category determines the label.
LEVELS = {"blocking": "likely_non_working", "warning": "subpar_needs_review", "info": "usable_with_listing_gaps"}


def audit_record(entry: dict[str, Any], findings: list[dict[str, Any]]) -> dict[str, Any]:
    """Bind the static assessment to the catalog entry and its observed findings."""
    counts = dict.fromkeys(LEVELS, 0)
    for finding in findings:
        severity, detail = finding["severity"], finding["detail"]
        if severity not in LEVELS or not isinstance(detail, str) or not detail.strip():
            raise ValueError(f"{entry['id']}: invalid mirror audit finding")
        counts[severity] += 1
    return {
        "skill_id": entry["id"],
        "name": entry["name"],
        "category": entry["category"],
        "source_repo": entry["source_repo"],
        "source_path": entry["source_path"],
        "mirrored_path": entry["mirrored_path"],
        "agent_ready_path": entry["agent_ready_path"],
        "risk_level": next((LEVELS[key] for key in LEVELS if counts[key]), "no_static_risk_found"),
        **{f"{key}_count": count for key, count in counts.items()},
        "findings": findings,
    }
