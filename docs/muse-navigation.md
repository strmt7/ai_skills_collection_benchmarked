# Can a guide help Muse find and fix the right code?

[Results and replay evidence](../artifacts/research/2026-12-27/muse-navigation/README.md)

This development study compares the same local Muse deployment with and
without the [coordinated change guide](../benchmarks/agent-effectiveness/development/muse-repair-v2/coordinated-change/SKILL.md).
Both conditions can request source code before editing. The primary
outcome is the fraction of assigned issues solved. More lookups, more
edits or shorter answers earn no credit.

## Tasks and evidence

Use every remaining Carbon issue in the [development group](../artifacts/external-benchmark-integrations/swe-multilingual-v1/README.md#which-tasks-are-reserved)
of SWE-bench Multilingual after the initial three controls. All seven
[environments](../artifacts/external-benchmark-integrations/swe-multilingual-v1/carbon-navigation.json) passed the unchanged,
reference and neutral edit checks. Each has at least one test that fails
before the repair and a set of passing tests to preserve.

The [plan digests](../benchmarks/agent-effectiveness/development/muse-repair-v2/plans.json) bind each issue,
production archive, guide, renderer, model settings and order. The
guide was published [before this study](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/b6611994aed7ea6f8d00e7daf70bd958a36bf844/benchmarks/agent-effectiveness/development/muse-repair-v2/coordinated-change/SKILL.md).
We froze the seven private plans before inference. The public protocol
was published during collection, before grading. No developer-written
issue, solution, sample replacement or judge enters the comparison.

| First condition | Carbon issues |
|---|---|
| Without guide | 2665, 2762, 3073, 3103 |
| With guide | 2752, 2981, 3098 |

Order alternates by platform image size and then issue ID. Each issue
gets one unscored readiness check, then two requests per condition in
sequence. Each request contains a single user message. The guided
condition prepends the same guide at both stages. Model settings and
interfaces stay fixed.

1. **Look up code.** Show the original issue with a 12 KiB production
   source preview. Muse may request identifiers or file regions. Only
   the first six nonempty lines are considered. No host paths, shell
   commands, test data or publisher patches are available to the model.
2. **Edit.** Pack the requested regions first and fill the remaining
   64 KiB source budget with lexical matches. Invalid or unmatched
   requests contribute no regions. Start a fresh request with the
   original issue and selected code. Never forward the earlier response
   text, other condition's queries or grading feedback. Exact replacements
   must match unique, visible original lines.
3. **Verify.** Reconstruct each request from the frozen inputs and that
   condition's verified response. Reject altered, repeated, overlapping
   or missing records. Report cache counts. The audit can verify what
   was sent and cannot establish erasure of server-side state.

## Counting outcomes

Grade after collection. A valid submission succeeds only if the
[publisher's evaluator](https://www.swebench.com/SWE-bench/guides/evaluation/)
resolves it in a fresh checkout. A malformed, empty or unchanged edit
is an unsuccessful delivery with no native verdict. Score a truncated
response as delivered. A transport failure, broken control or incomplete
grader record remains unresolved. Preserve every assignment, including
losses. Never request a better answer or replace a missing pair.

Report passes in each condition, paired wins, losses, ties and unresolved
issues. Compare the same completed pairs and give bounds for missing
pairs. Report regressions and skipped cases alongside the official
verdict. Inspect overlap with reference file paths only after collection
as a diagnostic. Other repairs can be valid. This study has one project,
one draw per condition and alternating order. It cannot establish a
general gain, a leaderboard result or release readiness.

The separation of interface, navigation and repair draws on
[SWE-agent](https://arxiv.org/abs/2405.15793) and
[Agent Retrieval Bench](https://arxiv.org/abs/2607.24882).
[Research on compact localization agents](https://arxiv.org/abs/2610.05099)
also studies specialized search models. This comparison uses Muse alone
and a deterministic source reader.

## Replay privately

Use the [qualified dataset, interpreter and per-task runtime declaration](../artifacts/external-benchmark-integrations/swe-multilingual-v1/README.md#replay-one-pair-of-controls).
Set `$run` to a new private directory per task outside Git, `$modelFile`
to a private file containing the approved model ID and `$task` to the full
publisher ID. From the repository root, prepare the requests without
sending them.

```powershell
$tool = 'tools/muse_navigation.py'
$common = @('--json', '--task', $task, '--directory', "$run/paired",
            '--parquet', $dataset, '--model-file', $modelFile)
$ready = ".venv/research/$([guid]::NewGuid())"
python -X utf8 -B $tool @common freeze --runtime $runtime --output $ready
$inputs = @('--responses', $run, '--archive', "$ready/base/sources.tar.gz")
```

Collect privately according to the [record format](muse-benchmarks.md#collect-and-score-privately).
After readiness at position 0, send position 1. Run the following
command with `$position = 2` and send the generated edit request. Send
position 3, then repeat with `$position = 4`. Check the reported hash
before each send. A fresh collection is a separate observation.

```powershell
python -X utf8 -B $tool @common advance @inputs --position $position
```

Audit the complete set before grading. Independently review the bound
submissions, then supply the verified `records_sha256` for that task.
Keep private requests, responses, patches and machine logs local.

```powershell
python -X utf8 -B $tool @common audit @inputs
python -X utf8 -B $tool @common grade --responses $run --records-sha256 $reviewedDigest --runtime $runtime --output ".venv/research/$([guid]::NewGuid())"
```
