---
name: "audit-augmentation"
description: "Augments Trailmark code graphs with external audit findings from SARIF static analysis results and weAudit annotation files. Maps findings to graph nodes by file and line overlap, creates severity-based subgraphs, and enables cross-referencing findings with pre-analysis data (blast radius, taint, etc.). Use when projecting SARIF results onto a code graph, overlaying weAudit annotations, cross-referencing Semgrep or."
metadata:
  source_skill_id: "trailofbits-skills-plugins-trailmark-skills-audit-augmentation-skill-md"
  category: "Security, compliance & risk"
  source_mirror: "../../../../../skills/by-category/security-compliance-risk/security-reference/audit-augmentation/SKILL.md"
  benchmark_status: "artifact_gated"
---

# audit-augmentation

Use this skill when its description matches the task or the source path clearly applies. Open the source mirror below only for needed implementation details, commands, assets, or references.

Before repository work, read and apply [Mandatory agent tools](../../../../../../docs/agent-tools.md): Caveman for every task, CocoIndex Code before broad code navigation, and Crawl4AI for web-page research. Retain actual execution evidence; do not claim unavailable tools ran. Repository-level rules remain controlling.

Follow `AGENTS.md` in one AI session. Support claims with files, commands, citations, or benchmark artifacts.

## Verification

- Source mirror: `../../../../../skills/by-category/security-compliance-risk/security-reference/audit-augmentation/SKILL.md`
- Source commit: `e8cc5baf9329ccb491bfa200e82eacbac83b1ead`
- [Static benchmark results](../../../../../../docs/benchmark-results.md)
- Runtime artifacts recorded by this entrypoint: `0`
- Assigned scenarios: `skill-proof-trailofbits-skills-plugins-trailmark-skills-audit-augmentation-skill-md`, `security-compliance-and-risk-owasp-benchmark`, `security-compliance-and-risk-owasp-juice-shop`, `security-compliance-and-risk-kubernetes-examples`

Do not claim this skill passed a runtime benchmark until a validated artifact exists.
