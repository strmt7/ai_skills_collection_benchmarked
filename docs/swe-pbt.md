# Check the task list for SWE-PBT

Use this check before generating tests or scoring patches with
[IBM SWE-PBT](https://github.com/IBM/SWE-PBT/tree/da29672b6ad3ba5f5e1abc52ac60c79a031aa0be).
The check reads instance IDs only. It needs Python 3.11–3.14, the standard
library and three local text files. It makes no network requests.

## Why the split matters

IBM's [preparation script](https://github.com/IBM/SWE-PBT/blob/da29672b6ad3ba5f5e1abc52ac60c79a031aa0be/test-generation/dataset_preparation.py)
selects issues from SWE-bench Verified. The [example scoring command](https://github.com/IBM/SWE-PBT/blob/da29672b6ad3ba5f5e1abc52ac60c79a031aa0be/README.md)
names SWE-bench Lite. At the revisions below, the two test splits share
93 IDs. Only 86 of those belong to IBM's 449-issue selection.

| Test split | IDs in split | Selected IDs present | Selected IDs missing |
| --- | ---: | ---: | ---: |
| [Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified/tree/c104f840cc67f8b6eec6f759ebc8b2693d585d4a) | 500 | 449 | 0 |
| [Lite](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Lite/tree/6ec7bb89b9342f664a54a6e0a6ea6501d3437cc2) | 300 | 86 | 363 |

Use Verified at both stages for the full selection. Choosing Lite during
grading would leave 363 planned tasks without a matching ID. This is a risk
when combining the examples. It says nothing about which configuration the
authors used to produce any published result.

## Check your inputs

1. Save the [original selection](https://raw.githubusercontent.com/IBM/SWE-PBT/da29672b6ad3ba5f5e1abc52ac60c79a031aa0be/test-generation/id_list.txt)
   as `id_list.txt` outside the checkout.
2. Export the entire `instance_id` column from the test split loaded at each
   stage. Save one ASCII ID per line in `generation.txt` and `grading.txt`.
   Use the inputs each stage actually reads. Do not copy one list over the
   other or export only the successful tasks.
3. Run this command from the checkout, substituting your paths.

```sh
python tools/check_swe_pbt_cohort.py --selection id_list.txt --generation generation.txt --grading grading.txt --json
```

In a Python preparation script, pass the complete column of IDs before
any filtering to this helper. Run it separately at both stages. Use a
fresh destination for each export.

```python
from pathlib import Path


def export_ids(ids, destination):
    with Path(destination).open("x", encoding="ascii", newline="\n") as output:
        for instance_id in ids:
            output.write(instance_id + "\n")
```

Exit code 0 means the supplied split memberships match each other and
cover the entire plan. Exit code 1 means the check failed. The JSON report
gives the counts, membership digests and reasons for rejection. Order and
LF or CRLF line endings do not affect membership. Blank lines, duplicate
IDs, unknown split memberships and inputs larger than 128 KiB are rejected.

## Plan a smaller study

Before seeing results, add `--plan planned.txt` to identify a nonempty
subset of IBM's selection. Keep the full input lists for both stages.
The report counts exclusions separately. The check never substitutes
the overlap for the requested plan. Using Lite at both stages on a
covered subset defines a separate experiment.

Record the report alongside the frozen protocol. Verify dataset revisions,
task content, eligibility, execution budgets and independent grading
separately. Matching IDs do not establish that the issue, environment or
reference patch is identical. Score test behavior before and after the
reference fix separately from final patch acceptance.

See the [membership audit](../artifacts/research/2026-12-15/swe-pbt-cohort/review.json)
for source hashes and independent checks. [PBT-Bench](pbtbench.md) is a
different benchmark with a different task list and metric.
