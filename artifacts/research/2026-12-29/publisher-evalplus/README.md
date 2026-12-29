# Grade Python responses from a verified draw

Use [EvalPlus 0.3.1](https://pypi.org/project/evalplus/0.3.1/) to compare
one response per condition on HumanEval+ and MBPP+. The primary outcome
requires the extracted module to pass both the base and additional tests.
The [publisher's scoring rule](https://github.com/evalplus/evalplus/blob/v0.3.1/evalplus/evaluate.py)
requires both verdicts. Raw modules and base-only results are separate
diagnostics. Never choose the better score for a task.

## Prepare the study

1. Merge [the two control IDs](withhold.json) into your exclusion file
   before [counting or drawing tasks](../publisher-draw/README.md).
   Include `--withhold` in every command. With only these two extra holds,
   the rehearsal frame has 127 HumanEval and 341 MBPP candidates.
   Check overlap, rights and all other exposures before registration.
2. Use the [pinned archives and evaluator wheels](../../../../tools/_evalplus_pilot.py)
   and [parser wheels](../../../../tools/_evalplus_extraction.py) in the
   directory supplied to `--evalplus`. From the project root, obtain the
   grader digest and record it as `grader_sha256` in each EvalPlus draft.

   ```powershell
   Push-Location tools
   try {
       python -c "from _publisher_evalplus import grader_sha256; print(grader_sha256())"
   } finally {
       Pop-Location
   }
   ```

3. Use the [window guide](../publisher-windows/README.md). Add
   `$common += @('--require-evalplus-grader')` before freeze and verify.
   Qualify the isolated Windows x64 controller, local Docker engine,
   pinned Linux image and reference programs before collecting model
   outputs. The flag checks code and package pins only. Follow the
   [registration protocol](../../../../docs/muse-benchmarks.md#register-the-comparison-before-inference).

## Execute bounded batches

After the complete response audit, set `$records` to its
`records_sha256` and `$runtime` to the verified runtime descriptor.
Use a new private directory below this checkout's ignored `.venv` as
`$grades`. Keep requests, responses and final results outside the checkout.
Set `$windows` to one through eight new four-digit IDs whose private
`plan.json` names `humaneval` or `mbpp`.

```powershell
$replay = $common + @('--study-sha256', $study, '--responses', $responses,
    '--records-sha256', $records, '--evalplus-grades', $grades)
python $tool grade-evalplus @replay --evalplus-runtime $runtime --grade-windows @windows
```

Only `grade-evalplus` runs submitted Python. It first rechecks every
response window across the study. It extracts code once per window,
runs each original reply in a fresh container and grades the extracted
module separately if its bytes changed. Never reuse a container between
submissions. The command refuses existing window directories and returns
counts only. Retain incomplete captures for adjudication. An interrupted
window prevents scoring. Do not select replacements or rerun until a
submission passes.

## Replay without execution

After all assigned Python windows finish, choose a new private output
path and omit the runtime and window arguments.

```powershell
python $tool score-evalplus @replay --outcomes $outcomes
```

Replay reconstructs the staged input from the original task, source,
wheels and exact answer. It checks extraction, worker output, container
closure and the window record. The summary reports paired wins, losses,
ties, rates by order, timeouts and truncations. Assigned case counts are
the sizes of the published splits. A failing program may stop early.
Each pair contributes one comparison even if its tests are numerous.

## Limits of this verification

The [controls](controls.json) exercised both graders on two deliberately
selected tasks. One has three base cases and no additional cases.
Its incorrect module passed the empty split but failed the base tests.
The validator rejects any discrepancy with the published case counts.
The larger 470-pair rehearsal checked membership, counts and aggregation
using synthetic decisions. It did not execute 470 reference solutions,
measure model performance or enroll any tasks.
