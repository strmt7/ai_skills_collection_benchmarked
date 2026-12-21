# How much text does one lookup add?

Direct installation used less text for the one-, four- and eight-guide examples. The library used less for the two larger examples. Package count alone cannot predict the result.

| Guides | Initial saving | Router | Search output | Saving after one lookup |
| ---: | ---: | ---: | ---: | ---: |
| 1 | -215 | 1256 | 250 | -1721 |
| 4 | 2 | 1256 | 705 | -1959 |
| 8 | 280 | 1256 | 705 | -1681 |
| 48 | 3068 | 1256 | 699 | 1113 |
| 52 | 3334 | 1256 | 704 | 1374 |

Positive values mean fewer UTF-8 bytes with the library. Run `python artifacts/research/2026-12-18/lookup-cost/verify.py` from the repository root to check the table against [recorded inputs](observations.json).

## Method

The starting point is the difference between scripted Codex CLI 0.179.0 first requests with project guidance. For 52 guides, those messages totaled 31,854 bytes for direct installation and 28,520 for the library. The 3,334-byte difference is about 10.5% of the direct message text. Using only the extra listing and project guidance as a denominator would give 77.2%.

For each selection, both rebuilt package manifests had to match the worker captures. The direct path reads the known wrapper and linked guide once. The library path reads the router, runs one default `python -I -B library/find --task` query, reads its JSON output with LF line endings, then opens the target wrapper and guide. The target had to appear in the results. Both paths reached identical guide bytes and equally long wrappers. The router and lookup output therefore account for the difference after the initial request.

The first four selections use the [earlier layout study](../layout-cost/README.md) and the same Python task. The last uses a queue task with a later package set. These are development examples. No universal crossover, search accuracy, model usage or task performance follows from them. Tool call framing, common policy reads, optional references, retries and later turns are outside the calculation. The verifier checks accounting and recorded identities. Rebuilding the exact packages requires the original candidate Git trees.
