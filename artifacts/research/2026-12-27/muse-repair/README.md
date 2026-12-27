# Can Muse fix a repository issue with one edit request?

**Neither condition solved the issue.** We rehearsed the full path from
a public SWE-bench Multilingual issue to native grading on Carbon 3005.
This one pair is excluded from confirmation and the percentage chart.

| Muse condition | What arrived | Native result |
|---|---|---|
| Without a skill | The five original lines and five replacement lines were identical. No patch. | No submitted code to grade |
| With the guide | One file changed. Git applied the edit and the resulting bytes matched the proposal. | Unresolved. The same 34 cases passed and one failed. |

The [observations](observations.json) record the missing patch as a null
native result. Both responses finished within budget. A fresh replay of
the saved answers reproduced the submitted patch digest and every case
status. Producing an applicable patch alone provides no evidence of a fix.

After grading, we counted file overlap without reading reference code
into either prompt. The publisher patch listed five paths, four in the
tracked production sources. Three of the four appeared in the excerpts.
The submitted change touched one of those paths. This cannot tell us
whether the excerpts contained the necessary lines or whether a different
solution was possible. We cannot attribute the failure to retrieval alone.

The [next draft](../../../../benchmarks/agent-effectiveness/development/muse-repair-v2/coordinated-change/SKILL.md)
asks the reader to check whether the active caller reaches the proposed
change and to predict its effect before delivery. It is untested with
Muse. Evaluate that hypothesis on fresh tasks with equal source access.
Keep this task retired from guide selection.

## What did the model see?

We used the original public issue and the publisher's base revision.
The [selection rule](../../../external-benchmark-integrations/swe-multilingual-v1/README.md#can-a-real-repair-be-graded)
left one qualified development environment. The two other environments
remain on hold. We selected this task for an execution rehearsal before
seeing any model output. It cannot count toward confirmation.

The model had no filesystem, shell or network access. The controller
projected only the issue, identifier and base revision from the pinned
Parquet file. It exported the tracked production directory from Git in
the pinned image. It admitted 910 PHP files. No tests, reference edits,
grading logs, hints or repository history entered the task message.

[Source selection](../../../../tools/_swebench_editor.py) uses 40-line
windows. It looks for identifiers shared with the issue and weights
each by the inverse of its frequency across windows. Ties use path and
line order. It packs windows under 64 KiB and joins adjacent selections.
Both requests received the same 32 excerpts across 18 files. Useful
code may be absent. The selection uses neither guide text nor solutions.

The [experimental guide](../../../../benchmarks/agent-effectiveness/development/muse-repair-v1/coordinated-change/SKILL.md)
asks the reader to follow a concrete example across callers and preserve
a neighboring behavior. It was written before projecting the issue.
We supplied it directly. This checks how a delivered guide works and
leaves automatic discovery unmeasured.

Both requests used the same Muse deployment, one user message, xhigh
reasoning, a 4,096-token generation limit including reasoning, no tools
and one attempt. A separate readiness control preceded the pair. We sent
the unguided request first to prevent prior exposure to the guide within
this run. This order cannot separate treatment from order effects.
The controller checks request bytes, unique response IDs, reported cache
counts, non-overlapping times and a single deployment revision. We did
not reset the shared server. These checks cannot rule out prior training
exposure or independently prove a server-side cache reset.

## How was the patch checked?

The same editor accepts exact whole-line replacements on visible code.
It rejects missing, ambiguous or overlapping matches without guessing
the intended edit. It constructs a unified diff from the original files.
We separate failure to submit from a submitted patch's native result.

The workflow separates locating code, editing and checking the patch,
informed by [Agentless](https://arxiv.org/abs/2407.01489) and
[Google's code review guidance](https://abseil.io/resources/swe-book/html/ch09.html).
It uses [SWE-bench prediction records](https://www.swebench.com/SWE-bench/guides/evaluation/)
and the original test script, parser and grading functions. This is a
local editor and isolated execution harness, with no leaderboard claim.

Before inference, the unchanged checkout and a two-file blank-line
control each passed 34 of 35 tests with identical case outcomes.
The publisher's repair passed all 35. Each submission gets a separate
fresh checkout. The runner checks the actual bytes of every edited
file inside the container before grading. A failed control, missing
test case or inconsistent record prevents acceptance.

## Reproduction

Use the [publisher inputs and private runtime declaration](../../../external-benchmark-integrations/swe-multilingual-v1/README.md#replay-one-pair-of-controls).
Set `$modelFile` to a private file containing the approved model ID.
Use an empty private workspace outside Git for `$run`. Each Docker
replay requires a fresh output directory under the ignored `.venv`.
With the same isolated Python and SWE-bench environment as the controls,
run from the repository root.

```powershell
$tool = 'tools/muse_repair.py'
$common = @('--directory', "$run/paired", '--json')
$inputs = @('--parquet', $dataset, '--runtime', $runtime, '--model-file', $modelFile)
python -X utf8 -B $tool @common freeze @inputs --output ".venv/research/$([guid]::NewGuid())"
```

This prepares the two requests without sending them. For the original
private run, keep the readiness record and serial responses under
`$run` following the [collection protocol](../../../../docs/muse-benchmarks.md#collect-and-score-privately).
Audit the complete evidence before running any submitted code. Check
the digest against the reviewed record, then replay on the qualified host.

```powershell
python -X utf8 -B $tool @common audit --responses $run
python -X utf8 -B $tool @common grade @inputs --responses $run --records-sha256 $reviewedDigest --output ".venv/research/$([guid]::NewGuid())"
```

Private logs, machine configuration, patches and raw answers stay off
GitHub. A new inference is a different observation.
