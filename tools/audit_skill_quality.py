#!/usr/bin/env python3
"""Audit all mirrored skills for likely subpar or non-working conditions."""

from __future__ import annotations

import argparse
import json
import re
from html import escape
from pathlib import Path
from typing import Any

import _catalog_publication as publication
import build_catalog
from _skill_links import review_links
from _skill_risk import audit_record

ROOT = Path(__file__).resolve().parents[1]
AUDIT_DATA = "data/skill_risk_audit.json"
AUDIT_REPORT = "docs/skill-risk-findings.md"

SCRIPT_EXPECTED_CATEGORIES = {
    "DevOps, cloud & operations",
    "Science, research & data analysis",
    "Security, compliance & risk",
    "Testing, QA & benchmarking",
}

SUBAGENT_PATTERNS = [
    re.compile(r"\bsubagents?\b", re.IGNORECASE),
    re.compile(r"\bparallel agents?\b", re.IGNORECASE),
    re.compile(r"\bmulti-agent\b", re.IGNORECASE),
    re.compile(r"\bTask subagents?\b", re.IGNORECASE),
]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def table_cell(value: Any) -> str:
    text = escape(" ".join(str(value).splitlines()), quote=False)
    return re.sub(r"([\\|`\[\]*_])", r"\\\1", text)


def missing_markdown_links(skill_dir: Path, text: str) -> list[str]:
    """Return all unresolved candidates, including code examples, for readiness checks."""
    return review_links(skill_dir, text).targets()


def audit_entry(entry: dict[str, Any], manifest_entry: dict[str, Any]) -> dict[str, Any]:
    mirror = ROOT / entry["mirrored_path"]
    skill_file = mirror / "SKILL.md"
    text = skill_file.read_text(encoding="utf-8") if skill_file.is_file() else ""
    resources = entry.get("resources") or {}
    findings: list[dict[str, Any]] = []

    def add(severity: str, code: str, detail: str) -> None:
        findings.append({"severity": severity, "code": code, "detail": detail})

    if not skill_file.is_file():
        add("blocking", "missing-skill-file", "The mirrored directory has no root SKILL.md.")
    if not entry.get("has_required_frontmatter"):
        add(
            "blocking",
            "missing-required-frontmatter",
            "The source SKILL.md lacks required name/description frontmatter.",
        )
    if manifest_entry.get("name_conflict_group"):
        add("warning", "duplicate-skill-name", "This skill name collides with another source; bulk install is unsafe.")
    links = review_links(mirror, text)
    if links.linked or links.examples:
        details = []
        if links.linked:
            details.append("Local links or images unavailable inside this skill: " + ", ".join(links.linked) + ".")
        if links.examples:
            details.append("Check code examples for required files or placeholders: " + ", ".join(links.examples) + ".")
        findings.append(
            {
                "severity": "blocking",
                "code": "missing-local-link" if links.linked else "unresolved-example-target",
                "detail": " ".join(details),
                "linked_targets": links.linked,
                "example_targets": links.examples,
            }
        )
    if entry.get("line_count", 0) > 500:
        add(
            "warning",
            "oversized-skill",
            "SKILL.md exceeds 500 lines and may waste context unless split into references.",
        )
    if entry["category"] in SCRIPT_EXPECTED_CATEGORIES and not resources.get("has_scripts"):
        add(
            "warning",
            "no-executable-validator",
            "This category benefits from executable validators, but no scripts/ directory was observed.",
        )
    if not resources.get("has_agents_metadata"):
        add(
            "info",
            "missing-agent-metadata",
            "No agents/openai.yaml metadata was observed for listing UI compatibility.",
        )
    if any(pattern.search(text) for pattern in SUBAGENT_PATTERNS):
        add(
            "warning",
            "delegation-conflict-in-source",
            "Mirrored source mentions delegated AI work; repository AGENTS.md overrides it with single-session execution.",
        )

    return audit_record(entry, findings)


def render_report(results: dict[str, Any]) -> str:
    summary = results["summary"]
    targets = [finding for item in results["skills"] for finding in item["findings"] if "linked_targets" in finding]
    linked = sum(len(item["linked_targets"]) for item in targets)
    examples = sum(len(item["example_targets"]) for item in targets)
    examples_only = sum(not item["linked_targets"] for item in targets)
    lines = [
        "# Skill Risk Findings",
        "",
        "Use this static, source-backed evidence to check a skill before installation. Read its findings and verify required files in your environment. A skill can still fail at runtime even when no static risk was found.",
        "",
        "## Summary",
        "",
        f"- Skills audited: `{summary['skill_count']}`",
        f"- Likely non-working: `{summary['likely_non_working']}`",
        f"- Subpar / needs review: `{summary['subpar_needs_review']}`",
        f"- Usable with listing gaps: `{summary['usable_with_listing_gaps']}`",
        f"- No static risk found: `{summary['no_static_risk_found']}`",
        "",
        "## Check local resources",
        "",
        f"The audit found **{linked} unresolved link or image targets** and **{examples} additional candidates "
        f"inside code examples**. For {examples_only} skills, every flagged path came from an example.",
        "",
        "Each target counts once per skill. A linked destination takes precedence over an example. "
        "Paths outside the individual mirror are unavailable even if a sibling skill contains the file. "
        "Check the original directory before relying on a link.",
        "",
        "[CommonMark](https://spec.commonmark.org/0.31.2/#fenced-code-blocks) treats code as literal text. "
        "Examples can still refer to required resources, placeholders or files the user must generate. "
        "Both groups stay blocking until reviewed. The audit checks HTML anchors and images. Dynamic paths and other embedded resources need separate checks.",
        "",
        "## Findings",
        "",
        "| Risk | Skill | Category | Blocking | Warnings | Key findings |",
        "|---|---|---|---:|---:|---|",
    ]
    for item in results["skills"]:
        if item["risk_level"] == "no_static_risk_found":
            continue
        key_findings = " ".join(f"{finding['code']}: {finding['detail']}" for finding in item["findings"])
        lines.append(
            f"| `{item['risk_level']}` | `{item['skill_id']}` | {table_cell(item['category'])} | "
            f"{item['blocking_count']} | {item['warning_count']} | {table_cell(key_findings)} |"
        )
    if len(lines) == 18:
        lines.append("| none | none | none | 0 | 0 | none |")
    return "\n".join(lines) + "\n"


def run() -> dict[str, Any]:
    """Audit the current catalog and its corresponding skill mirrors.

    Returns
    -------
    dict
        Build date, aggregate findings and result records for each catalog entry.
    """
    catalog = load_json(ROOT / "data" / "skills_catalog.json")
    manifest = {entry["id"]: entry for entry in load_json(ROOT / "included" / "skills" / "manifest.json")}
    skills = [audit_entry(entry, manifest[entry["id"]]) for entry in catalog]
    summary = {
        "skill_count": len(skills),
        "likely_non_working": sum(1 for item in skills if item["risk_level"] == "likely_non_working"),
        "subpar_needs_review": sum(1 for item in skills if item["risk_level"] == "subpar_needs_review"),
        "usable_with_listing_gaps": sum(1 for item in skills if item["risk_level"] == "usable_with_listing_gaps"),
        "no_static_risk_found": sum(1 for item in skills if item["risk_level"] == "no_static_risk_found"),
    }
    return {
        "audit_version": 1,
        "generated_on": build_catalog.BUILD_DATE,
        "summary": summary,
        "skills": skills,
    }


def _publish_audit(results: dict[str, Any], rendered: str) -> None:
    """Publish the two audit outputs through the recoverable staging journal.

    Parameters
    ----------
    results : dict
        Complete audit envelope for the generated JSON file.
    rendered : str
        Markdown report for the same envelope.

    Raises
    ------
    OSError
        If a destination is unsuitable or either report cannot be published.
    ValueError
        If a path is linked, uses an unsupported type or changed during staging.
    """

    def build(staged: Path) -> None:
        write_json(staged / AUDIT_DATA, results)
        report = staged / AUDIT_REPORT
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(rendered, encoding="utf-8", newline="\n")

    transaction, journal = publication.prepare(ROOT, (AUDIT_DATA, AUDIT_REPORT), build, files_only=True)
    publication.publish(ROOT, transaction, journal)


def build_parser() -> argparse.ArgumentParser:
    """Declare generation, verification and reporting options for the skill audit."""
    parser = argparse.ArgumentParser(description="Audit mirrored skill quality and likely usability risks.")
    parser.add_argument("--check", action="store_true", help="Fail if generated audit artifacts are stale.")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the audit results JSON envelope to stdout instead of the human summary line.",
    )
    parser.add_argument(
        "--severity",
        choices=["blocking", "warning", "info", "any"],
        default="any",
        help="When used with --json, restrict the 'skills' array to entries with a finding at or above this severity.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Generate the mirrored-skill audit or check its recorded copies.

    Parameters
    ----------
    argv : list of str or None, optional
        Arguments excluding the executable name. ``None`` uses the process arguments.

    Returns
    -------
    int
        Zero once the audit is generated or its recorded files match. With
        ``--json``, severity filters the displayed skills while retaining the
        aggregate summary.

    Raises
    ------
    SystemExit
        If argument parsing exits or a freshness check finds stale output.
    """
    args = build_parser().parse_args(argv)
    results = run()
    data_path = ROOT / AUDIT_DATA
    doc_path = ROOT / AUDIT_REPORT
    rendered = render_report(results)
    if args.check:
        if load_json(data_path) != results:
            raise SystemExit("data/skill_risk_audit.json is stale")
        if doc_path.read_text(encoding="utf-8") != rendered:
            raise SystemExit("docs/skill-risk-findings.md is stale")
    else:
        _publish_audit(results, rendered)

    if args.json:
        if args.severity != "any":
            rank = {"blocking": 0, "warning": 1, "info": 2, "any": 3}
            threshold = rank[args.severity]
            filtered = [
                item for item in results["skills"] if any(rank[f["severity"]] <= threshold for f in item["findings"])
            ]
            output = {**results, "skills": filtered}
        else:
            output = results
        print(json.dumps(output, indent=2, sort_keys=True))
    else:
        print(
            "Skill risk audit: "
            f"{results['summary']['likely_non_working']} likely non-working, "
            f"{results['summary']['subpar_needs_review']} subpar/needs review, "
            f"{results['summary']['skill_count']} audited."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
