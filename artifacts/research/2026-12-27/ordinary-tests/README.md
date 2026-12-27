# Can an editor get useful feedback from the project's own tests?

A small check is feasible on these four development environments. It
does not cover every touched file. These controls use the **unchanged
project tests** from the base checkout. They never apply the publisher's
test patch. Muse received none of these results.

The first full-suite probe illustrates the time constraint. On issue
7523, the unmodified PHPUnit suite announced 34,846 cases. The last
complete progress line showed 10,620 cases at 30%. The 120-second limit
ended the process with status 124. There was no complete test report.
Do not score this as a test failure or infer a pass rate from progress.

## Narrow check on existing tests

We reused the [editor control](../../../../tools/muse_repair.py)
that inserts a blank line above a declaration in each of two visible
source files. For each `src/Path.php`, check only the corresponding
tracked `tests/PathTest.php`. Choose both paths from the control edit
before running any tests. Compare an untouched checkout with a separate
one containing only that edit.

| SWE-bench Multilingual issue | Installed PHPUnit | First path | Second path | Same identities and outcomes |
|---|---|---:|---:|---|
| PHP-CS-Fixer 7523 | 9.6.34 | 3 passed | 7 passed | Yes |
| PHP-CS-Fixer 7998 | 10.5.63 | 3 passed | 4 passed | Yes |
| PHP-CS-Fixer 8064 | 10.5.63 | Missing | 6 passed | Yes, for the available path |
| PHP-CS-Fixer 8075 | 11.5.55 | 5 passed | 8 passed | Yes |

[Observations](observations.json) count 36 case executions per condition
across the four checkouts. The projects share history. These are neither
36 independent tasks nor evidence that a defect would be detected.
The same missing file on both sides leaves the check incomplete.

## Does the check detect a broken contract?

In a separate control we changed only the public format name returned by
`GitlabReporter::getFormat()` and left `FixCommand` unchanged. The original
checkout passed both suites. With the incorrect name, the reporter suite
had one assertion failure and exit status 1 in **each of four checkouts**.
The command suite stayed green. The sets of case identities matched the
originals. The same defect across four versions tests the runner's
consistency. It does not represent four independent bugs or establish
coverage of other methods.

## Would those tests have caught Muse's earlier mistakes?

We replayed **all five applicable final patches** from the [installed
guide study](../muse-installed/README.md) against the original project
tests. Three other edits were rejected before submission. They have no
test verdict and remain failures in the original comparison.

| Issue | Earlier condition | Matching test file on the original code | Same file after the edit | Publisher resolved |
|---|---|---:|---:|---|
| 7523 | Without guides | 236 passed | 236 passed | No |
| 7998 | Without guides | 68 passed | 68 passed | No |
| 7998 | With guides | 68 passed | 68 passed | No |
| 8064 | Without guides | 17 passed | 17 passed | Yes |
| 8075 | Without guides | 71 passed | 65 passed, 6 failed | No |

The matching tests caught regressions in **one of four unresolved
submissions**. Three of the four submissions with green checks still
failed to fix the issue according to the publisher. These five edits
share a project and include two solutions to the same issue. Do not
estimate a general detection rate or compare the arms on this subset.

Each patch changed one source file. Test its counterpart and keep the
unchanged `FixCommand` suite as a second check. On every run the test
identities matched the original checkout and that second suite passed.
[Submission records](submissions.json) bind each observation to a
previously scored patch. This is a retrospective check. No model saw
the logs, and the original scores have not changed.

For a new repair, first reproduce the user's reported behavior. Check
that an assertion fails for the expected reason on the original code.
After editing, check the same assertion, a nearby case that should
stay unchanged and relevant project tests. If the behavior was never
reproduced, report that gap even when every existing test passes.

## Reproduce

Use the [publisher environments](../../../../docs/muse-transfer.md#replay-privately)
and the pinned dataset. Select each ID in the [four-issue allocation](../../../../benchmarks/agent-effectiveness/development/muse-installed/plans.json).
Use the corresponding runtime declaration and a new private output
directory under the checkout's ignored `.venv` each time.

```powershell
python tools/qualify_muse_feedback.py --task $task --parquet $dataset `
  --runtime $runtime --output $output --json
```

Use a second fresh directory and add `--control format` to exercise the
known defect. Read `detected` for that control. A setup error, changed
test inventory, skip or unrelated failure cannot satisfy it.

The [controller](../../../../tools/qualify_muse_feedback.py) runs the
project's installed PHPUnit with a 45-second limit per file. It checks
the actual source bytes, tracked test files, runner status and the hash
of sorted test identities with their outcomes. Read `ok` as a completed
observation. Require `all_clean` for two matching, nonempty files with
only passes and zero runner exit codes. A timeout, missing test or
changed result cannot pass that check.

For the retrospective replay use the [private study
records](../../../../docs/muse-installed.md) at the same revision.
Reconstruct each submitted edit with `_swebench_editor.render` from the
chosen answer and visible excerpts. Require the exact patch hash from
the [earlier observations](../muse-installed/observations.json) and
the changed source bytes from the archived submission. Add the original
`src/Console/Command/FixCommand.php` bytes to the file map passed to
`qualify_muse_feedback.script`. Leave the patch unchanged. Run
`_swebench_controls.controls` in the same pinned environment as above.
Use `qualify_muse_feedback.inspect` on both logs and check the case
identities and verdicts against the submission records. The public
test verifies coverage and agreement with the earlier scores. Repeating
execution requires the private edits.

Before using this feedback in a separate trial, qualify the actual
draft submission path, including a missing target and an interrupted
run. Keep the same operations, budgets and selection rules for both
conditions. Feedback from code under test is untrusted.
Only the independent publisher verdict can resolve a benchmark issue.
