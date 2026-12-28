# Publisher task inventory

**At most 4,155 distinct inputs remain after exact exclusions.** The count
comes from publisher records, before sampling or model requests. No study
was enrolled. No question, reference answer or hidden test is included here.

| Pinned source | Rows | Development IDs | Rows sharing an exact prompt after exclusions | Unshared rows |
|---|---:|---:|---:|---:|
| HumanEval+ | 164 | 24 | 0 | 140 |
| MBPP+ | 378 | 24 | 0 | 354 |
| GSM8K test | 1,319 | 4 | 0 | 1,315 |
| BIG-Bench Hard, three task files | 750 | 12 | 0 | 738 |
| IFEval | 541 | 40 | 0 | 501 |
| BigCodeBench Complete | 1,140 | 32 | 2 | 1,106 |
| **Total** | **4,292** | **136** | **2** | **4,154** |

Each row counts once. After excluding 136 IDs, no additional prompt matched
the exact content of a recorded development item. Two remaining BigCodeBench
IDs had identical complete prompts. Counting that prompt once gives the
upper bound. Setting both aside gives the unshared column. These are counts
of text inputs. Even different texts can describe the same task.

## Repeat the count

Use the [publisher inputs](../../../../docs/muse-benchmarks.md#register-the-comparison-before-inference)
for the development exposure check. Supply the two EvalPlus archives, the
GSM8K and three BBH files, and IFEval in their respective directories.
Point the last argument to the pinned BigCodeBench Parquet file. Use a
Python environment with PyArrow. The recorded check used PyArrow 27.0.0.

```powershell
$inputs = @('--evalplus', $evalplus, '--reasoning', $reasoning,
            '--ifeval', $ifeval, '--bigcodebench', $bigcodebench)
python tools/report_muse_population.py @inputs --json
```

Compare the decoded JSON with [the recorded inventory](inventory.json).
The reader checks source digests and row counts. It hashes the original
decoded prompt in UTF-8 before any formatting. Whitespace, case and line
endings matter. BigCodeBench reads only the task ID and complete prompt.
The JSON archives include other fields. Only publisher identity and
prompt text contribute to the comparison. No publisher code runs.

## Check proposed tasks

Use one unscored manifest per plan. Include all drafts in one invocation
to detect shared tasks across plans. A separate invocation cannot see
earlier drafts. Each file must be at most 2 MiB.

```powershell
python tools/report_muse_population.py @inputs --manifest $first --manifest $second --json
```

- Set `benchmark` to a key from `families` in the inventory. Use that
  family's `source_sha256`. For BBH this is the digest of the three
  filename-to-file-digest entries encoded as compact, sorted UTF-8 JSON.
- Include the remaining [protocol digests](../../../../docs/muse-benchmarks.md#register-the-comparison-before-inference)
  and a nonempty `pairs` array. Each entry contains only
  `publisher_id_sha256` and `task_sha256`. The ID uses the original
  [publisher namespace](../../2026-12-27/muse-exposure/README.md).
- Check the returned manifest and pair counts against the entire planned
  batch. A changed input, wrong source, repeated plan, reused task,
  missing task in the source or scored draft fails the check. Test that
  the draft includes every planned ID separately. The checker cannot
  infer omitted assignments or independently verify the study protocol.

Before enrollment, review near duplicates, shared repositories, training
exposure and usage rights. Reserve related tasks together. Qualify grading
with independent controls and check statistical power per claim. Keep
the [final confirmation requirements](../../../../docs/muse-benchmarks.md#final-benchmark-coverage)
separate from this inventory.

## Verification

A separate SQL recount from the original files reproduced the family counts
and distinct total. The Windows and Linux reports agreed. A mechanical check
with synthetic protocol digests exercised all 4,154 unshared rows across
six drafts. Splitting the two identical prompts into separate drafts failed
as expected. Neither control authorizes evaluation or counts as model evidence.
