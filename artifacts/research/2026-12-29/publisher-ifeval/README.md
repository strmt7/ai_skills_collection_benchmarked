# Score instruction following from an audited draw

Use [strict IFEval](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval/evaluation_lib.py#L72-L98)
for prompts with any number of requirements. The primary outcome is
whether the response met **every** requirement in the original prompt.
The secondary percentage counts requirements, which can be correlated
within a prompt. Use the paired prompt outcomes for inference.

## Before collecting responses

1. Prepare the [pinned verifier, dependencies and English tokenizer
   tables](../../../../tools/muse_ifeval.py) in a separate environment.
   Set `$python` to its Python executable and `$tables` to the directory
   containing `tokenizers/punkt_tab/english`. Keep the original publisher
   files alongside `input_data.jsonl` in the directory supplied to `--ifeval`.
2. From the repository root, record the [grader](../../../../tools/_publisher_ifeval.py)
   digest in the IFEval draft as `grader_sha256`. Keep the same source
   revision and environments for scoring.

   ```powershell
   Push-Location tools
   try {
       python -c "from _publisher_ifeval import grader_sha256; print(grader_sha256())"
   } finally {
       Pop-Location
   }
   ```

3. [Check all drafts](../publisher-draw/README.md#3-check-all-drafts-together)
   and prepare `$tool` and `$common` from the [window guide](../publisher-windows/README.md).
   Add the arguments below **before** its freeze and verify steps.
   Preflight checks the actual grader, including sentence splitting and
   language detection. Follow the [registration rules](../../../../docs/muse-benchmarks.md#register-the-comparison-before-inference)
   before inference.

   ```powershell
   $common += @('--require-ifeval-grader', '--ifeval-python', $python, '--ifeval-tokenizers', $tables)
   ```

## After the complete audit

Use the audited `records_sha256` as `$records` and choose a new private
`$outcomes` file outside both the checkout and the run directories.

```powershell
python $tool score-ifeval @common --study-sha256 $study --responses $responses --records-sha256 $records --outcomes $outcomes
```

The controller repeats the audit across all suites. It sends task IDs
and final answers to a fresh local interpreter through standard input.
The verifier receives the original prompt in both conditions. Truncated
replies stay in the denominator. The private file contains paired
decisions. The summary separates prompt outcomes by presentation order,
instruction totals, token counts, truncations and unscored suites.

## Interpret detector errors

The [publisher implementation](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval/instructions.py#L157-L164)
accepts a language requirement when detection raises an exception.
Replay fixes the [detector seed](https://pypi.org/project/langdetect/1.0.9/)
and Python random seed at zero. It preserves those grades and reports
exceptions, affected prompts and affected passes separately for each arm.
Review these counts alongside the result. A pass in this group cannot
establish language proficiency.

The [controls](controls.json) used numeric and empty text on the 499
IFEval prompts in the [rehearsal draw](../publisher-draw/README.md).
The numeric input passed 95 prompts, including 19 with detector errors.
Empty text passed none. These synthetic replies add zero model comparisons.
