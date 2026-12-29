# Grade a BigCodeBench Complete subset

Use this procedure for the pinned [BigCodeBench Full v0.1.4](https://huggingface.co/datasets/bigcode/bigcodebench/tree/b74c0d0bf70d2c0bc459be537895cca163007f1a)
with the [0.2.5 evaluator](https://pypi.org/project/bigcodebench/0.2.5/).
Report results as **BigCodeBench Complete, restricted library subset**.
The comparison uses the original module in each response, with no
extraction, calibration or retries. It cannot establish full-suite
performance or automatic skill selection.

## Choose the population before drawing

Use the [publisher inputs](../../2026-12-28/publisher-population/README.md#repeat-the-count).
Combine [the eight reserved IDs](withhold.json) with any other reviewed
exclusions in `$reserved`. Set `$holds` to a new private file. The eight
IDs cover two previous EvalPlus controls, two BigCodeBench controls and
four tasks with duplicate method names. Python replaces earlier methods
with the same name. The existing grader rejects that ambiguity.

```powershell
python tools/draw_muse_sample.py @inputs --withhold $reserved --bigcodebench-holds $holds --json
$inputs += @('--withhold', $holds)
python tools/draw_muse_sample.py @inputs --json
```

Check each exit code and require `ok` before proceeding. Keep this exact
`$inputs` array for the [draw](../publisher-draw/README.md) and all window
commands. The first command applies the existing [library and prompt
restrictions](../../../../tools/_bigcodebench.py) without the earlier
sequence filter. It reads no tests or solutions to decide those additional
holds. The second command computes the usable frame. Retain the file
and both digests. Predeclare the task count, seed source, effect size
and treatment of interruptions before collecting responses.

## Qualify every selected task

Use the reviewed local Windows x64 controller and pinned Linux Docker
runtime. Set `$assets` to the [locked wheel directory](../../../../benchmarks/agent-effectiveness/development/muse-library-functions/wheels.json),
`$runtime` to the verified runtime descriptor and `$evidence` to a new
private directory under this checkout's ignored `.venv`. Keep requests
and responses outside the checkout. The current lock retains the
[open Pillow finding](../../../../docs/development-status.md#hosted-failures-and-repair-order).

From the repository root, record this digest as `grader_sha256` in the
BigCodeBench draft before checking the batch.

```powershell
Push-Location tools
try {
    python -c "from _publisher_bigcodebench import grader_sha256; print(grader_sha256())"
} finally {
    Pop-Location
}
```

Prepare `$tool` and `$common` from the [window guide](../publisher-windows/README.md).
Before freeze, set `$windows` to one through eight new four-digit BigCodeBench
window IDs. Windows follow draw order, four pairs per window. Each suite
starts a new window. Repeat the control command for every assigned window.

```powershell
$common += @('--bigcodebench-assets', $assets, '--bigcodebench-evidence', $evidence)
python $tool control-bigcodebench @common --bigcodebench-runtime $runtime --grade-windows @windows
python $tool freeze @common
python $tool verify @common --study-sha256 $study
```

Take `$study` from freeze. Verify its full `controls_sha256` again before
inference. Every reference must pass and every empty module must fail
in a separate container. A timeout, missing control or unexpected result
blocks the study. Keep the original assignments and evidence. Do not
substitute other tasks. Follow the [registration rules](../../../../docs/muse-benchmarks.md#register-the-comparison-before-inference).

## Grade and replay

After auditing the entire batch, use its `records_sha256` as `$records`.
Run the capture command for each group of windows. Score once all windows
are complete, with a new private outcome file.

```powershell
$replay = $common + @('--study-sha256', $study, '--responses', $responses, '--records-sha256', $records)
python $tool grade-bigcodebench @replay --bigcodebench-runtime $runtime --grade-windows @windows
python $tool score-bigcodebench @replay --outcomes $outcomes
```

Only control and grade launch containers. Offline replay reconstructs
each input packet and checks worker output, unique containers, cleanup,
window records and the full response audit. A publisher timeout counts
as a failed attempt and appears separately. Truncated replies stay in
the denominator. Report raw wins and losses by first condition alongside
the paired percentages. The declared method count cannot tell you how
many methods executed before a failure.

## What was verified

The [rehearsal](controls.json) found 427 of 1,103 screened candidates
with at least one unavailable top-level import. The pinned image lacked
57 of 146 module names found by parsing references and tests. Of 224
tasks matching the metadata restrictions, none had a missing top-level
module. Import discovery cannot verify submodules, native resources,
dynamic imports or runtime behavior.

One of those 224 tasks had duplicate test names. Two others were used
for the native controls and synthetic comparison. This leaves 221
candidates here and 3,052 across the six suites before further review.
Only the two controls ran. The experiment made no model requests and
adds zero confirmation tasks.
