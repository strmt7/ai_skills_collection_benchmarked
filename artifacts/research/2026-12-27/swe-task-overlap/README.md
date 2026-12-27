# How many distinct issues are there?

**2,391 rows represent 707 distinct issue IDs.** The six public views
share 12 source repositories and 698 distinct repository and base commit
pairs. The identity check found no conflicting repository or base commit
for any repeated ID. These numbers measure source overlap. They add zero
tasks to the [confirmation count](../../../../docs/muse-benchmarks.md#final-benchmark-coverage).

| Test split or view | Rows | Also in SWE-bench Verified | Also in SWE-bench Lite |
|---|---:|---:|---:|
| SWE-bench Verified | 500 | 500 | 93 |
| SWE-bench Lite | 300 | 93 | 300 |
| SWT-Bench Verified ZeroShotBase | 433 | 433 | 88 |
| SWT-Bench Verified ZeroShotPlus | 433 | 433 | 88 |
| SWT-Bench Lite ZeroShotBase | 276 | 90 | 276 |
| TDD-Bench Verified | 449 | 449 | 86 |

The [SWT-Bench variants](https://github.com/logic-star-ai/swt-bench/blob/be12d4c8e7a5315a6bd60b0cad72736e96a4af3e/README.md#datasets)
supply different context. Both Verified variants contain the same 433
IDs. The [TDD-Bench filter](https://github.com/IBM/TDD-Bench-Verified/blob/3df8be066e486789d0b8e0d2865a3a4422b4560f/dataset_preparation.py)
selects 449 IDs, 399 of which also occur in SWT-Bench Verified.
Its original parent file and the newer Verified file have different
digests. All 500 projected records agree. The parent is an input to
the filter and does not add another 500 rows to the table.

Repairing a defect and writing a test for it are different activities.
Keep separate measurements. For the breadth requirement, count the
underlying issue only once and keep all versions on the same side of
the development and confirmation split. Shared codebases and unseen
duplicates can make the effective sample smaller still.

## Check the counts

Save the eight [pinned inputs](sources.json) outside Git under the file
names used as keys. Use an isolated Python environment with PyArrow
27.0.0, the version used for this check. Run from the repository root.

```powershell
python tools/check_swe_task_overlap.py --inputs $directory --check --json
```

The check verifies the input bytes, projects only `instance_id`, `repo`
and `base_commit` and applies IBM's ID list without running downloaded
code. It compares all [pairwise intersections](overlap.json). The ID
digest hashes the sorted original identity digests joined by one LF,
with no trailing newline. No prompts, patches, grades or model calls
are needed. The check cannot establish training exposure, legal rights
to redistribute a dataset or equivalence of tasks with different IDs.
