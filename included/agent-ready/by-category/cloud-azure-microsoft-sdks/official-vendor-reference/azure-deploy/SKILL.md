---
name: "azure-deploy"
description: "Execute Azure deployments for ALREADY-PREPARED applications that have existing .azure/deployment-plan.md and infrastructure files. DO NOT use this skill when the user asks to CREATE a new application \u2014 use azure-prepare instead. This skill runs azd up, azd deploy, terraform apply, and az deployment commands with built-in error recovery. Requires .azure/deployment-plan.md from azure-prepare and validated status from."
metadata:
  source_skill_id: "microsoft-skills-github-plugins-azure-skills-skills-azure-deploy-skill-md"
  category: "Cloud, Azure & Microsoft SDKs"
  source_mirror: "../../../../../skills/by-category/cloud-azure-microsoft-sdks/official-vendor-reference/azure-deploy/SKILL.md"
  benchmark_status: "artifact_gated"
---

# azure-deploy

Use this skill when its description matches the task or the source path clearly applies. Open the source mirror below only for needed implementation details, commands, assets, or references.

Before repository work, read and apply [Mandatory agent tools](../../../../../../docs/agent-tools.md): Caveman for every task, CocoIndex Code before broad code navigation, and Crawl4AI for web-page research. Retain actual execution evidence; do not claim unavailable tools ran. Repository-level rules remain controlling.

Follow `AGENTS.md` in one AI session. Support claims with files, commands, citations, or benchmark artifacts.

## Verification

- Source mirror: `../../../../../skills/by-category/cloud-azure-microsoft-sdks/official-vendor-reference/azure-deploy/SKILL.md`
- Source commit: `a2c05249c4a20103dd954ca702467aa328aac031`
- [Static benchmark results](../../../../../../docs/benchmark-results.md)
- Runtime artifacts recorded by this entrypoint: `0`
- Assigned scenarios: `skill-proof-microsoft-skills-github-plugins-azure-skills-skills-azure-deploy-skill-md`, `cloud-azure-and-microsoft-sdks-kubernetes-examples`, `cloud-azure-and-microsoft-sdks-opentelemetry-demo`, `cloud-azure-and-microsoft-sdks-sec-edgar-companyfacts`

Do not claim this skill passed a runtime benchmark until a validated artifact exists.
