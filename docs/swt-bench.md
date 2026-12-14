# Export an SWT-Bench test prediction

Use this adapter to turn two completed Windows workspace captures into one
[unit-test prediction](https://swtbench.com/?results=verified). It covers
additions and edits to ordinary UTF-8 Python test files. The two captures
must come from the same controller. Use a fresh publisher run ID for each
attempt so previous results cannot be reused.

## Before the attempt

Record the task in a JSON object and freeze it with the study configuration.
Keep the publisher reference patch and evaluator outside the subject workspace.
Give each condition the same issue, source revision, test access and budget.

| Field | Required value |
| --- | --- |
| `instance_id` | Publisher case identifier |
| `model_name_or_path` | Unique run label using ASCII letters, digits, dots, underscores or hyphens, beginning with a letter or digit |
| `test_roots` | Nonempty list of repository-relative test directories, such as `["test"]` |
| `collection_policy` | Complete resource and exclusion policy used for both captures |
| `baseline_manifest_sha256` | SHA-256 of the baseline collection's exact `result.json` bytes |

Both identifiers have a 128-character limit. Use a separate label for each
repetition. Independently check the baseline against the public source revision
and the planned file modes. This byte-based adapter assumes regular files
with mode `100644`. It cannot verify executable bit changes.

## Export and verify

Stop the subject before collection. Set `$task` to the frozen JSON path,
`$baseline` and `$submission` to the two `collection` directories, and
`$git` to the qualified absolute Git executable path. Set `$prediction` to a
new `.json` file outside both attempt directories, under an existing parent.

```powershell
.\dev.ps1 python tools/export_swt_prediction.py --task $task `
  --baseline-collection $baseline --submission-collection $submission `
  --git $git --output $prediction
```

The exporter checks both launch records, process results, native manifests
and every captured file. It derives a Git patch in temporary storage and
applies it to a private index. The reconstructed tree of changes must match
the submission. SWT-Bench 1.3.0's vanilla preprocessing must preserve the
patch and extract the same test paths. Keep the printed receipt with the
prediction and verify its `prediction_sha256` before grading.

A nonzero exit means no usable prediction was produced. Preserve the attempt
and its error. The exporter rejects the entire change for any deletion,
out-of-scope edit, binary data, unsupported path, ambiguous directive or
patch that the publisher would rewrite. Supported paths contain only ASCII
letters, digits, dots, slashes, underscores and hyphens and end in `.py`.
The limits are 64 changed files, 2 MiB of combined before and after test
bytes and a 4 MiB patch. A path match alone cannot establish that a test
is meaningful or that a submission followed the task rules.

## Score separately

Use the [publisher evaluator](https://github.com/logic-star-ai/SWT-Bench/tree/443e03b385089bf8bd787fb8b79fb9a49b7bfb2a0)
with `--predictions_path` pointing to the new JSON, `--patch_types vanilla`
and a fresh isolated grader. Retain the report, actual patches and logs
from both revisions. Check the same test identity before and after the
fix. Count only results admitted by the frozen study protocol.

[Capture and patch controls](../artifacts/research/2026-12-14/swt-collection-export/review.json)
cover replay of the archived SQLFluff fixture.
[Publisher grader controls](../artifacts/research/2026-12-14/swt-bench-sqlfluff-recovered-fixture/REPRODUCE.md)
cover the earlier independent grading runs. The combined live subject and
grader route still needs [study qualification](benchmark-subject-policy.md).

