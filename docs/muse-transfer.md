# Does a repair guide transfer to another project?

[Results and replay evidence](../artifacts/research/2026-12-27/muse-transfer/README.md)

The [first navigation study](../artifacts/research/2026-12-27/muse-navigation/README.md)
found a regression and an inapplicable edit with the guide. The
[revision](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/192de69e6992eb137772e5603289cd973ae1fb2d/benchmarks/agent-effectiveness/development/muse-repair-v3/coordinated-change/SKILL.md)
was published before selecting these issues. This comparison tests it
against unaided Muse on the same inputs. Comparing percentages between
projects would conflate the guide change with task difficulty.

## Selection before inference

Stay with PHP to reuse the qualified editor and grader. Among remaining
development projects with regression cases, choose the one with the
smallest eligible Linux/AMD64 image by reported compressed size. Include
every issue in that project. Keep the original issue, production code
and native grader from [SWE-bench Multilingual](../artifacts/external-benchmark-integrations/swe-multilingual-v1/README.md).
No locally authored problems count.

[Environment checks](../artifacts/external-benchmark-integrations/swe-multilingual-v1/README.md#can-the-same-controls-qualify-a-second-project)
qualified four of ten PHP-CS-Fixer tasks. The [manifest](../benchmarks/agent-effectiveness/development/muse-repair-v3/plans.json)
retains the other six as unassigned. Draw two eligible issues without
replacement for guide-first order using system randomness. Freeze the
draw and all four plans before the first request. Replays use this order.

| First condition | Issues |
|---|---|
| Without guide | 7523, 8064 |
| With guide | 7998, 8075 |

## What counts

Use the [same two stages](muse-navigation.md#tasks-and-evidence) in each
condition. Each gets one navigation request and one edit request, with
identical model settings, 12 KiB preview and 64 KiB editing context.
Prepend the guide only in the guided condition. Reconstruct the edit
context solely from that condition’s lookups and original sources.
Send one fresh message per request. Audit request bodies, order, cache
counts and response identities. These checks cannot prove a server reset.

The primary measure is the percentage of assigned issues with a submitted
repair resolved by the publisher. Use the [same counting rules](muse-navigation.md#counting-outcomes)
for invalid edits, missing pairs, regressions and uncertainty. Record both
wins and losses. Never retry an answer, replace an issue or inspect grades
to decide when to stop. Any inspection of reference locations comes after
collection and earns no credit. All ten issues remain development data.
A single project with four pairs cannot establish a general effect.

## Replay privately

Use the [pinned dataset and runtime](../artifacts/external-benchmark-integrations/swe-multilingual-v1/README.md#replay-one-pair-of-controls).
Set `$task` to an assigned publisher ID, `$modelFile` to the approved model
ID file and `$run` to a new private location outside Git per issue. Prepare
all four plans from this revision before collecting any replies.

```powershell
$tool = 'tools/muse_transfer.py'
$manifest = '643a84042e860a86248f876599008b8c8c24f954c11d210bc94c8f94be80f69e'
$common = @('--json', '--task', $task, '--run', $run, '--manifest-sha256', $manifest,
            '--parquet', $dataset, '--model-file', $modelFile)
$ready = ".venv/research/$([guid]::NewGuid())"
python -X utf8 -B $tool @common freeze --runtime $runtime --output $ready
$archive = "$ready/base/sources.tar.gz"
```

Follow the [private collection format](muse-benchmarks.md#collect-and-score-privately).
After readiness at position 0, send position 1. Prepare and send position
2, send position 3, then prepare and send position 4. Check the digest of
each body. The command below prepares only the selected edit request.

```powershell
python -X utf8 -B $tool @common advance --archive $archive --position $position
```

Audit all four pairs before grading. Review the submitted changes and
set `$reviewedDigest` to that task’s audited `records_sha256`. Keep the
requests, replies, patches and raw logs private.

```powershell
python -X utf8 -B $tool @common audit --archive $archive
python -X utf8 -B $tool @common grade --records-sha256 $reviewedDigest --runtime $runtime --output ".venv/research/$([guid]::NewGuid())"
```
