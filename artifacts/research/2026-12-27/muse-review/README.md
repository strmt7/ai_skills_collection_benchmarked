# Does the guide improve review of the same draft?

**Muse resolved 1/4 issues (25%) with the guide and 1/4 (25%) without
it.** The same issue passed both times. All four pairs tied. These
are exposed development tasks from one SWE-bench Multilingual project.
They contribute zero new confirmation tasks.

Both reviews began with the same unguided draft and the same ordinary
test and issue reproduction results. Only the guided request included
the [earlier repair guide](../../../../benchmarks/agent-effectiveness/development/muse-repair-v3/coordinated-change/SKILL.md).
See the [comparison design](../../../../benchmarks/agent-effectiveness/development/muse-review/README.md)
and [summary](summary.json). No guide was available in the baseline
request. The guide could affect the review only.

| Issue | Feedback on the common draft | Without guide | With guide |
| --- | --- | --- | --- |
| 7523 | Ordinary tests passed. The reported failure persisted. | Replaced, failed | Kept, failed |
| 7998 | Both checks passed. | Replaced, failed | Kept, failed |
| 8064 | A test errored. The public checks did not complete. | Replaced, passed | Replaced, passed |
| 8075 | Ordinary tests failed. The public checks passed. | Rejected | Rejected |

The editor accepted three answers per condition. Each preserved all
321 previously passing publisher cases on those three issues. Both
answers on 8075 reached 4,096 generated tokens and failed the edit format.
They count as failures. No answers were retried. There were no missing
publisher verdicts for accepted edits.

### What survived the review?

We [rechecked the final edits](final-checks.json) after grading.
**All six passed the targeted ordinary tests. Four also passed the
public examples. Only two passed the publisher's tests.** Both final
edits on 7523 still reproduced the reported failure. Both on 7998
passed both visible checks and failed the independent case. On 8064
both replaced a draft with test errors and resolved the issue.

This supplemental replay used the original
[test selection](../../../../tools/_muse_draft_feedback.py) and
[example runner](../../../../tools/replay_muse_examples.py).
For each accepted answer we reconstructed the exact patch from the
review and checked it against both saved predictions. We ran its
selected tests on unchanged and edited checkouts, then compared case
identities and outcomes. We also ran each issue's examples against
unchanged code, the publisher repair and both submitted patches when
available. Controls had to match the previous reproduction. Missing
edits have a null entry. The final checks did not change any grades.

## What this tells us

The guide coincided with two decisions to keep an unsuccessful draft.
On 7523, the reviewer already had evidence that the defect persisted.
On 7998, the checks supplied no such warning. A review procedure needs
to distinguish a known failure from a gap in test coverage. The
unguided replacements also failed on both issues. Changing a draft
alone did not solve either problem.

These data cannot isolate the effect of feedback because both conditions
received it. The comparison does not test discovery, guide use while
drafting or the whole catalog. Four ties do not establish equivalence.
The bounds in the summary cover missing verdicts only. They say nothing
about sampling uncertainty on future tasks.

## Independence and repeatability

All eight requests were fixed before generation. Removing the guide
restored the exact baseline bytes for each pair. A single user message
carried each review. No output from one review entered another. Two
pairs began with the guide and two without. All responses had distinct
identifiers. The service reported cached input tokens for three baseline
requests and one guided request. We could verify request separation.
We could not verify a server reset.

All answers were collected before grading. Neutral edits reproduced the
original failures and the reference repairs passed. Two fresh executions
agreed on all six submitted patches, both rejections, case statuses and
publisher grades. Only the elapsed time in each submission log differed.

## Recheck the comparison

From the repository root, recompute the summary and check the recorded
counts, pair assignments and bounds. This needs no model access.

```powershell
python tools/report_muse_review.py --check --json
```

[Observations](observations.json) contain outcomes and usage. They omit
private messages, generated patches and local paths. Independent
regrading requires the private run, the exact [input inventory](../../../../benchmarks/agent-effectiveness/development/muse-review/inputs.json)
and the [qualified publisher environments](../../../../docs/muse-installed.md#replay-the-evidence-privately).
The public summary check alone cannot establish what ran.

### Replay an existing private run

Use the original Python environment. Set `$inputs` to a directory with
one subdirectory per issue key. Recover six files per issue without
adding line endings.

| File | Source |
| --- | --- |
| `navigation`, `draft` | Original unguided assistant content as UTF-8 bytes from the installed study |
| `project_unchanged`, `project_edited` | The unguided ordinary test logs `unchanged.log` and `reference.log` from the draft replay. Here the second file tests the candidate draft. |
| `public_unchanged`, `public_edited` | The issue reproduction logs `unchanged.log` and `default_draft.log` |

Point `$archives` at the directory of `<issue-key>.tar.gz` sources,
`$dataset` at the publisher test parquet file, `$modelFile` at the
deployment identifier file and `$runtimes` at the issue directories
containing qualified `runtime.json` files. Set `$run` to the private
session root. Compare the plan and audit digests with the published
observations before executing any patch.

```powershell
$tool = "tools/muse_review.py"
$record = Get-Content "artifacts/research/2026-12-27/muse-review/observations.json" -Raw | ConvertFrom-Json
$common = @("--inputs", $inputs, "--archives", $archives, "--parquet", $dataset,
            "--model-file", $modelFile, "--json")
$session = @("--run", $run, "--expect-plan", $record.plan_sha256)
python $tool @common plan
if ($LASTEXITCODE) { throw "Unverified inputs" }
python $tool @common audit @session
if ($LASTEXITCODE) { throw "Unverified session" }
```

For a new private collection, `freeze` with the same arguments as
`audit` writes requests to an unused directory outside the checkout.
It does not invoke a model. A different run needs its own audited
records digest and remains exploratory on these exposed tasks.

For the recorded run, choose two new output directories under the ignored
`.venv` as `$first` and `$second`. Execute only in the qualified environment.
Preserve any failed capture. Compare both sets of grades and the
underlying logs.

```powershell
$bound = @("--expect-records", $record.isolation.records_sha256)
foreach ($pass in $first, $second) {
  python $tool @common capture @session @bound --runtimes $runtimes --output $pass
  if ($LASTEXITCODE) { throw "Capture incomplete" }
}
foreach ($pass in $first, $second) {
  python $tool @common score @session @bound --output $pass
  if ($LASTEXITCODE) { throw "Grading incomplete" }
}
```
