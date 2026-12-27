# Which tasks are unavailable for final evaluation?

The [inventory](../../../../data/muse_development_tasks.json) contains
288 distinct publisher identities. The original 264 comprised 140 tasks
from six [development comparisons](../../../../docs/muse-benchmarks.md)
and the entire 124-task SWE-bench Multilingual development group. The
[installed Python comparison](../muse-python-transfer/README.md)
reserves 24 more tasks. This count
includes unused tasks. It measures neither attempts nor successes.

The [registration check](../../../../tools/_confirmation.py) rejects
a match before considering outcomes. It repeats during final coverage
verification. Use the same namespace and ID in derived benchmarks, even
when a task is translated, given extra tests or presented differently.

| Namespace | ID convention | Excluded |
|---|---|---:|
| `humaneval` | Full publisher task ID, including `HumanEval/` | 24 |
| `mbpp` | Full task ID in the pinned source, including `Mbpp/` | 24 |
| `gsm8k` | `test.jsonl/` and zero-based row | 4 |
| `bbh` | Task JSON filename, slash and zero-based example index | 12 |
| `ifeval` | Original record key in decimal | 40 |
| `aime` | Four-digit year, slash and the pinned dataset's original ID | 60 |
| `swe-bench` | Original `instance_id` across benchmark variants | 124 |

## Check the selection

For the first six namespaces, [reconstruct the public inputs](../../../../docs/muse-benchmarks.md#verify-the-tasks-without-a-model)
with `tools/verify_muse_inputs.py` for `python`, `python-transfer`, `reasoning`, `ifeval`,
`ifeval-followup`, `aime25` and `aime26`. Each check reads pinned
publisher files and verifies IDs, messages and assignment order.
For AIME, IDs start at zero in the 2025 source and one in the corrected
2026 source. Map other editions to these IDs before comparison.

For SWE-bench, [replay the allocation](../../../external-benchmark-integrations/swe-multilingual-v1/README.md#repeat-the-check).
The list follows that allocation's original order. Its compact JSON
digest must match the development group in the published result. All
issues from these 14 projects were assigned to development together.
The remaining 176 issues still require separate qualification.

## Limits

This check catches identical source identities. It cannot recognize
an undisclosed alias, a paraphrase or a task in pretraining. Review
overlap in source prompts, repositories, test data and related families
before committing a final study. When a new development family is added,
record the source mapping and update the inventory, its digest and replay
checks together. Keep the source tasks and model transcripts private.
