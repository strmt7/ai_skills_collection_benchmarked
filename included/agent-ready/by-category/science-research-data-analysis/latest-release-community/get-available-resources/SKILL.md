---
name: "get-available-resources"
description: "This skill should be used at the start of any computationally intensive scientific task to detect and report available system resources (CPU cores, GPUs, memory, disk space). It creates a JSON file with resource information and strategic recommendations that inform computational approach decisions such as whether to use parallel processing (joblib, multiprocessing), out-of-core computing (Dask, Zarr), GPU."
metadata:
  source_skill_id: "k-dense-ai-scientific-agent-skills-scientific-skills-get-available-resources-skill-md"
  category: "Science, research & data analysis"
  source_mirror: "../../../../../skills/by-category/science-research-data-analysis/latest-release-community/get-available-resources/SKILL.md"
  benchmark_status: "artifact_gated"
---

# get-available-resources

Use this skill when its description matches the task or the source path clearly applies. Open the source mirror below only for needed implementation details, commands, assets, or references.

Before repository work, read and apply [Mandatory agent tools](../../../../../../docs/agent-tools.md): Caveman for every task, CocoIndex Code before broad code navigation, and Crawl4AI for web-page research. Retain actual execution evidence; do not claim unavailable tools ran. Repository-level rules remain controlling.

Follow `AGENTS.md` in one AI session. Support claims with files, commands, citations, or benchmark artifacts.

## Verification

- Source mirror: `../../../../../skills/by-category/science-research-data-analysis/latest-release-community/get-available-resources/SKILL.md`
- Source commit: `eb20fb0dcb0b1dadaa3db2737188f0755bbc4770`
- [Static benchmark results](../../../../../../docs/benchmark-results.md)
- Runtime artifacts recorded by this entrypoint: `0`
- Assigned scenarios: `skill-proof-k-dense-ai-scientific-agent-skills-scientific-skills-get-available-resources-skill-md`, `science-research-and-data-analysis-cellxgene-census`, `science-research-and-data-analysis-chembl`, `science-research-and-data-analysis-ome-ngff-samples`

Do not claim this skill passed a runtime benchmark until a validated artifact exists.
