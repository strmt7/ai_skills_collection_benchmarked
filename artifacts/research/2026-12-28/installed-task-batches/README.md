# When does a task get a recommendation?

Strict lookup offered a guide for **4 of 80 coding prompts (5%)** with
permission to read and edit code and to read and run tests. This measures
the chance to see a guide on these inputs. It does not measure relevance,
successful use or a model's ability to solve a problem.

| Earlier development inputs | Prompts | No declaration | Missing actions | No scope match | Topic mismatch | Offered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EvalPlus, first and transfer studies | 48 | 32 | 3 | 8 | 4 | 1 |
| BigCodeBench Complete | 32 | 21 | 1 | 4 | 3 | 3 |
| IFEval | 40 | 33 | 0 | 0 | 7 | 0 |
| AIME 2025 and 2026 | 60 | 37 | 18 | 3 | 2 | 0 |

## How to interpret an empty result

The [pinned library](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/2596f7ed85e9b0b32428ca9a512d8480a0a33df9)
contained 130 maintained guides. Only 13 declared procedures and nine
supported at least one procedure with these permissions.

Strict lookup checks the top match across the entire library. It skips a
guide without an eligible procedure. For an eligible guide it also checks
for words in the name or description and any required topic. Each row
counts the first reason for declining. A different first match could have
a different outcome. This study did not try substitutes.

An omitted guide can be the right decision. None of the prompts has a
label for which guide, if any, should be used. The four offers are not
four correct selections. The results also cannot explain outcomes of
earlier runs that supplied a guide directly. An agent that rewrites a task
as a shorter search may get different results.

Before widening recommendations, review undeclared procedures by skill
family. Check the actual actions needed and retain abstention when a task
is unrelated or access is insufficient. Evaluate selection and outcomes on
fresh tasks with independent relevance judgments. Keep these tasks out of
confirmation.

## Reproduce the counts

From the checkout root, use a Python environment with the benchmark
dependencies and local copies of the [development inputs](../../../../docs/muse-benchmarks.md).
Pass dataset directories, including the two separate AIME directories.
The pinned commit must be present in Git history.

```powershell
python artifacts/research/2026-12-28/installed-task-batches/verify.py `
  --evalplus $evalplus --bigcodebench $bigcodebench --ifeval $ifeval `
  --aime25 $aime25 --aime26 $aime26
```

The verifier reconstructs the earlier library, checks the manifest and
runs the checkout's lookup code against those files. It checks frozen
assignments for EvalPlus, BigCodeBench and IFEval, strips the harness
prefix from coding prompts and uses the original AIME problem statements.
It counts each query once. No answers, model requests or grades enter the
lookup. The [record](review.json) binds the ordered recommendation pages
and the counts. Its separate timing trials use eight example searches
and include interpreter startup. Those timings are specific to one host.
