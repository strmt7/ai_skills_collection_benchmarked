# Does Python guidance improve sequence processing?

The measured guide showed **no advantage over default** on these 24
public tasks. The model returned directly usable Python that passed both
test sets on one task with the guide, five with default instructions and
four with Karpathy. With the publisher's code extractor, the respective
counts were 17, 18 and 17.

The [measured guide](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/06a5cc5be8640bae172382ed227b9805abc9fbc1/included/improved/skills/python-ordered-work/SKILL.md)
was longer than the current revision. These scores apply only to that version.

## Results

Each row counts the same 12 tasks within one dataset. The base column
counts passes on the original tests. The extended column requires a pass
on **both** the original tests and EvalPlus's additional tests. A response
that hit the token limit was still graded as delivered.

| Dataset | Guidance | Base | Extended | Hit output limit | Input tokens | Output tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| HumanEval | Default | 4 | 3 | 1 | 2,788 | 3,589 |
| HumanEval | Karpathy | 3 | 3 | 0 | 10,324 | 2,946 |
| HumanEval | Ordered work | 3 | 1 | 1 | 19,408 | 4,185 |
| MBPP | Default | 2 | 2 | 0 | 1,428 | 2,937 |
| MBPP | Karpathy | 1 | 1 | 0 | 8,964 | 2,672 |
| MBPP | Ordered work | 0 | 0 | 0 | 18,048 | 3,566 |

Compare the measured guide
with each control on the same task. A win means only the guide passed
both test sets. A loss means only the control passed. Ties include shared
failures.

| Dataset | Control | Wins | Losses | Ties | Unresolved |
| --- | --- | ---: | ---: | ---: | ---: |
| HumanEval+ | Default | 0 | 2 | 10 | 0 |
| HumanEval+ | Karpathy | 0 | 2 | 10 | 0 |
| MBPP+ | Default | 0 | 2 | 10 | 0 |
| MBPP+ | Karpathy | 0 | 1 | 11 | 0 |

Across both subsets, input and output totaled 45,207 tokens with the
guide, 10,742 with default and 24,906 with Karpathy. The three conditions
received the same generation budget. Relative to default, each use of the guide
added 1,385 prompt tokens and Karpathy added 628.

## How much did the delivery format matter?

Of 72 replies, 57 began with a Markdown fence after leading whitespace.
None of those 57 passed directly. After seeing that pattern, we froze
a [secondary analysis](../artifacts/research/2026-12-26/evalplus-sequences/extraction-plan.json)
and applied EvalPlus's [sanitize function](https://github.com/evalplus/evalplus/blob/v0.3.1/evalplus/sanitize.py)
to all 72 replies with the corresponding entry point. This changed 68
replies. We regraded every result with the same evaluator. The extractor
can also discard unrelated definitions, so the change cannot be attributed
to fence removal alone.

| Dataset | Guidance | Base after extraction | Extended after extraction |
| --- | --- | ---: | ---: |
| HumanEval | Default | 10 | 9 |
| HumanEval | Karpathy | 11 | 9 |
| HumanEval | Ordered work | 11 | 9 |
| MBPP | Default | 10 | 9 |
| MBPP | Karpathy | 9 | 8 |
| MBPP | Ordered work | 8 | 8 |

All ten original successes still passed. The 42 additional successes
came from fenced replies. On HumanEval+ the guide gained one task and
lost one against each control. On MBPP+ it gained one and lost two
against default and gained one and lost one against Karpathy.
The [extracted results](../artifacts/research/2026-12-26/evalplus-sequences/extracted.json)
are a second view of the same model calls. No additional generation
or choice between answers was allowed.

## What changed in the skill

The [revised entrypoint](../included/improved/skills/python-ordered-work/SKILL.md)
focuses on transformation contracts. Workers, cancellation and retention
now have a [dedicated reference](../included/improved/skills/python-ordered-work/references/ordered-streams.md).
The entrypoint fell from 6,379 to 1,612 UTF-8 bytes. The two documents
together use 4,657 bytes. These are file sizes. The revision still needs
an independent evaluation on fresh tasks.

## What the pilot measures

We used [EvalPlus 0.3.1](https://github.com/evalplus/evalplus/releases/tag/v0.3.1)
with the full [HumanEval+ 0.1.10](https://github.com/evalplus/humanevalplus_release/releases/tag/v0.1.10)
and [MBPP+ 0.2.0](https://github.com/evalplus/mbppplus_release/releases/tag/v0.2.0)
input archives. We selected public prompts containing a whole word matching
list, tuple, sequence, array or iterable, including plurals. This admitted
90 of 164 and 194 of 378 tasks respectively. Sorting by the SHA-256 of
`python-sequences-v1/` followed by the publisher task ID selected the first
12 in each group. This simple filter can include a sequence mentioned
only in an example.

The [frozen plan](../artifacts/research/2026-12-26/evalplus-sequences/plan.json)
interleaves the two datasets. Each of the six possible orders occurs twice
per dataset. We sent one request per condition and task to Qwen3.5:9b with
a fixed seed and a limit of 1,536 output tokens. Each request started with a fresh
conversation. The only difference within each triple was the appended guide.
Default received none. The [Karpathy baseline](https://github.com/multica-ai/andrej-karpathy-skills/blob/2c606141936f1eeef17fa3043a72095b4765b9c2/skills/karpathy-guidelines/SKILL.md)
and the collection condition each received one complete entrypoint.

For the primary comparison we graded each reply as a complete Python
module without extraction, repair or retry. A fresh offline container ran the publisher's
`check_correctness` with its standard time limits, special cases and fast
checking. The [worker](../tools/_evalplus_worker.py) loads that function
and the MBPP input converter from the pinned wheel without importing the
model generation clients. It uses EvalPlus's own reference execution and
test runner. This is a task-level use of the publisher evaluator on a subset.
It does not run the full leaderboard command.

These results describe one model without file access or execution tools.
The tasks are public and could have appeared in training. Each task counts
once, regardless of how many tests it has. This sample cannot establish
a general benefit for interactive agents, ordered concurrency or other models.
Keep these tasks for development and exclude them from confirmation.

## Recompute the published comparison

Run from the checkout root. The first two commands prepare and check the
pinned inputs. Choose an empty cache outside tracked source. An existing
cache is reused when its contents match.

```powershell
$assets = ".venv/benchmarks/evalplus"
$study = "artifacts/research/2026-12-26/evalplus-sequences"
python tools/prepare_karpathy_baseline.py
python tools/evalplus_pilot.py --assets $assets prepare
python tools/evalplus_pilot.py --assets $assets summarize `
    --plan "$study/plan.json" --observations "$study/observations.json" `
    --extracted "$study/extracted.json" --verify-requests
```

With the cache ready, replay works offline. It recomputes assignments,
checks the [observations](../artifacts/research/2026-12-26/evalplus-sequences/observations.json)
against the plan and verifies the native result digests. The optional
`--verify-requests` reconstructs each request using the prepared baseline
and the exact guide from the Git commit in the plan. Omit the option for
an archive or shallow checkout missing that commit. Checking model delivery and raw execution requires
the private records described in the [review](../artifacts/research/2026-12-26/evalplus-sequences/review.json).

## Grade a separate submission

On a Windows x64 controller, use a [local Linux Docker runtime](native-benchmark-controller.md)
with the image digest in the plan. Use `schedule` to see the selected IDs.
Keep the controller, evaluator assets and reports separate from the model.

```powershell
$hash = (Get-FileHash -Algorithm SHA256 $solution).Hash.ToLowerInvariant()
python tools/evalplus_pilot.py --assets $assets grade --task HumanEval/29 `
    --runtime $runtime --output .venv/benchmarks/evalplus-run-01 `
    --solution $solution --sha256 $hash
```

Supply the original file and its independently recorded digest. To run
a reference control, replace both solution options with `--reference-control`
and choose a new output directory. Exit zero means the grader returned
a measurement. Check `result.base` and `result.plus` for the actual verdict.
A reference control never counts as a model response.

To reproduce the separate extraction step, pass a UTF-8 JSON array of
one to 72 objects, each containing only `task_id` and the original reply
as `solution`. Keep that file and the outputs private. The extractor writes
numbered Python files and a digest manifest in the declared order. Run
`grade` separately for each file.

```powershell
python tools/evalplus_pilot.py --assets $assets prepare --with-extractor
$hash = (Get-FileHash -Algorithm SHA256 $entries).Hash.ToLowerInvariant()
python tools/evalplus_pilot.py --assets $assets extract --entries $entries `
    --sha256 $hash --runtime $runtime --output .venv/benchmarks/evalplus-extraction-01
```
