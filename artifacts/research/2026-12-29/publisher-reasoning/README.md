# Score reasoning tasks from an audited draw

Use this offline replay for GSM8K and the three BIG-Bench Hard (BBH)
task groups in the [publisher inventory](../../2026-12-28/publisher-population/README.md).
It compares Muse with and without explicit guidance. It cannot establish
that the model discovered a useful guide on its own.

## Before collecting responses

1. From the repository root in the locked development environment, obtain
   the digest of the [grader](../../../../tools/_publisher_reasoning.py).
   Keep the same checkout and interpreter for the replay.

   ```powershell
   Push-Location tools
   try {
       python -c "from _publisher_reasoning import grader_sha256; print(grader_sha256())"
   } finally {
       Pop-Location
   }
   ```

2. Set `grader_sha256` in each reasoning draft to that digest. The digest
   covers the scorer, answer extraction, response decoding and JSON reader.
   Retain the exact source revision separately. Include a prespecified
   analysis plan, meaningful effect size and handling of interruptions.
3. [Verify the draw](../publisher-draw/README.md#3-check-all-drafts-together).
   Reuse the [window commands](../publisher-windows/README.md) with
   `--require-reasoning-grader` on both `freeze` and `verify` to catch a
   mismatch before inference. Follow the [registration rules](../../../../docs/muse-benchmarks.md#register-the-comparison-before-inference)
   before making any requests.

## After the complete delivery audit

Retain `records_sha256` from the independent audit as `$records`.
Use the same inputs and a new private outcome file outside the checkout
and evidence directories.

```powershell
python $tool score-reasoning @common --study-sha256 $study --responses $responses --records-sha256 $records --outcomes $outcomes --json
```

The command repeats the entire audit, including any other benchmark
families. It checks every graded response against the digest from that
audit. Missing attempts, changed records and changed grader code prevent
a result. Omit `--outcomes` for a read-only replay. Compare
`outcomes_sha256` across replays. The private file contains the ordered
draft identities and Boolean results for review. It contains no prompts,
answers or machine identifiers.

## Read the results

- **GSM8K** uses the [publisher's first marked number](https://github.com/openai/grade-school-math/blob/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/dataset.py#L23-L40).
  Commas are removed. A missing marker fails. A later correction cannot
  replace the first marked number.
- **BBH** uses strict equality with the [published targets](https://github.com/suzgunmirac/BIG-Bench-Hard/tree/9ee07bd481feebf959a6b59d61ea57bdcf30964d/bbh)
  after trimming outer whitespace. Report deduction, arithmetic and object
  tracking separately. The pooled figure weights each selected task
  equally. This is a three-group subset with our direct answer format.
- **Paired comparison** reports percentages, collection-only wins,
  default-only wins, ties and the difference in percentage points.
  Both conditions use the same denominator. Truncated replies stay in
  the calculation and are scored on the available final answer.
  `by_first` describes different subsets. It cannot isolate an order
  effect. `unscored_pairs` lists families that require other graders.
- **Evidence limits** apply to every result. Neither a score nor an
  output digest proves independence, absence of prior exposure, server
  reset or statistical superiority. Apply the registered decision rule
  separately. Replay alone earns zero confirmation credit.

## Qualification

[Controls](controls.json) include comparisons with the original GSM8K
extractor, a replay of earlier development responses and synthetic
records for the full six-suite draw. The full rehearsal exercised
successful and failing answers on both sides. Removing an attempt in
the last window invalidated the entire result. No new model requests
were made.
