# AI Skills Collection Benchmarked

<!-- BEGIN GENERATED BADGES -->
[![Codecov](https://img.shields.io/codecov/c/github/strmt7/ai_skills_collection_benchmarked?label=Codecov&logo=codecov)](https://codecov.io/gh/strmt7/ai_skills_collection_benchmarked)
[![cocoindex-code](https://img.shields.io/static/v1?label=&message=cocoindex-code&color=555&logo=github&logoColor=white)](https://github.com/cocoindex-io/cocoindex-code)
[![caveman](https://img.shields.io/static/v1?label=&message=caveman&color=555&logo=github&logoColor=white)](https://github.com/JuliusBrussee/caveman)
[![crawl4ai](https://img.shields.io/static/v1?label=&message=crawl4ai&color=555&logo=github&logoColor=white)](https://github.com/unclecode/crawl4ai)
[![Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/workflows/offline-validation.yml/badge.svg)](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/workflows/offline-validation.yml)
[![Ruff](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/workflows/ruff.yml/badge.svg)](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/workflows/ruff.yml)
[![Mypy](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/workflows/mypy.yml/badge.svg)](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/workflows/mypy.yml)
[![Secret scan](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/workflows/secret-scan.yml/badge.svg)](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/workflows/secret-scan.yml)
[![Python 3.11–3.14](https://img.shields.io/badge/python-3.11%20%E2%80%93%203.14-blue.svg)](https://devguide.python.org/versions/)
[![andrej-karpathy-skills](https://img.shields.io/static/v1?label=&message=andrej-karpathy-skills&color=555&logo=github&logoColor=white)](https://github.com/multica-ai/andrej-karpathy-skills)
<!-- END GENERATED BADGES -->

> Early alpha: this repository is experimental. Many entries may be incomplete, incompatible, stale, or unsuitable for a given environment. Use it at your own risk; the maintainers accept no responsibility for results, failures, or downstream use.

**Security notice:** Avoid running the `ppt-master` local SVG editor until its
[browser-origin issue](docs/ppt-master-security.md) has a qualified repair.

Find a skill for a specific task, inspect its source and load it in your agent.
Each entry links to a pinned upstream revision. Maintained versions and packaging
repairs are separate choices.

## Use the collection

Search the maintained skills from a Windows checkout. Omit `--maintained`
to search the original collection, or [browse online](docs/catalog/index.md).

```powershell
.\dev.ps1 python tools/package_skills.py find --task "Test a parser with generated inputs and round-trip properties" --maintained
```

[Read the results and choose a version](docs/installation.md#find-a-skill-before-exporting)

- [Install and load a skill](docs/installation.md)
- [Search an extracted library offline](docs/installation.md#find-a-skill-in-an-extracted-library) without cloning the repository
- [Browse selected skills](docs/selected-skills.md)
- [Read the user guide](docs/README.md) for compact entrypoints and original skill mirrors

## Review the evidence

**Keep guidance opt-in.** In a [fresh 24-task Python study](artifacts/research/2026-12-29/screened-python-results/README.md),
Muse with the guide gained 4.17 percentage points on HumanEval+ and
tied on MBPP+. One answer accounted for the gain. MBPP base-only
results fell 8.33 points. Automatic search offered no guide on these
requests. The collection has yet to demonstrate a reliable advantage.

On [AIME 2026](artifacts/research/2026-12-27/muse-aime26/README.md),
Muse scored 16/30 (53.33%) both ways with the same explicit answer format.
On [AIME 2025](artifacts/research/2026-12-26/muse-aime/README.md),
the score rose from 33.33% to 56.67%, but formatting may explain the gain.
Neither comparison establishes better reasoning.

On [40 paired Muse tasks](artifacts/research/2026-12-26/muse-pairs/README.md),
giving the model a guide changed no outcomes.
On [12 IFEval prompts](artifacts/research/2026-12-26/muse-ifeval/README.md),
Muse met every requirement on 10 prompts without guidance and 9 with a
writing guide. On [28 different prompts](artifacts/research/2026-12-26/muse-ifeval-followup/README.md),
a shorter guide tied at 23/28 (82.14%).
[Compare scores by task](docs/muse-benchmarks.md) before choosing a guide.

On 4,096 [SkillRet training requests](artifacts/research/2026-12-20/retrieval-depth/README.md),
the first three results contained at least one labeled skill for 3,801
requests and every label for 1,553. For requests with three labels, only
37 of 1,431 had all three in the first page.
[Compare search depths](docs/installation.md#how-many-results-should-i-read)
before relying on one suggestion for a multi-step task.

Across two [test-generation comparisons](docs/testgeneval.md), none of the
24 distinct generated files passed unchanged. Rebuilding suites from selected
fragments yielded 23 passes, including seven from files that failed to compile.
An advantage over an unguided coding agent remains unproven.

[Source policy](docs/source-policy.md) · [Methodology](docs/methodology.md)

| Collection snapshot | Count |
| --- | ---: |
| Source-backed skills, mirrors and compact entrypoints | 673 each |
| Skill categories | 15 |
| Selected repository entries | 80 |
| Scenario templates | 718 |
| Minimum scenarios per covered skill | 3 |
| Repaired overlays | 34 |
| Experimental LLVM overlays | 2 |
| External benchmark adapters with smoke artifacts | 14 |

[Benchmark suite](docs/benchmarks.md) · [Catalog checks](docs/benchmark-results.md) · [Readiness and research](docs/README.md#evidence-and-references)

## Contribute

[Contributing guide](CONTRIBUTING.md) · [Development handoff](docs/development-handoff.md) · [Changelog](CHANGELOG.md)

For local validation on Windows x64, run:

```powershell
.\dev.ps1 doctor
.\dev.ps1 python tools/validate_catalog.py
```

Missing validation dependencies install automatically from verified, locked
inputs into an owned cache. No preinstalled Python or global package changes
are required. First-time setup needs network access. See the
[development guide](docs/development.md) for setup, reproducible regeneration
and supported validation platforms, and [contributing](CONTRIBUTING.md) for all
checks and their [GitHub Actions workflows](.github/workflows/).
