# Which tasks are unavailable for final evaluation?

The [inventory](../../../../data/muse_development_tasks.json) binds
346 tasks to exact source content. The [original Muse comparisons](../../../../docs/muse-benchmarks.md)
account for 140. The full SWE-bench Multilingual development group adds
124. The [installed Python comparison](../muse-python-transfer/README.md)
adds 24. Earlier TestEval and SkillsBench work adds another 26. The
[BigCodeBench allocation](../../2026-12-28/muse-library-functions/README.md)
reserves 32 more. Include
controls and entire allocations even when Muse never received the task.

We also reserve IDs from earlier development selections. The combined
**375 IDs include aliases**. They do not measure unique tasks, attempts
or model successes.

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
| `testeval` | Decimal publisher `task_num` | 25 |
| `skillsbench` | Publisher task directory name | 1 |
| `bigcodebench` | Full publisher ID including `BigCodeBench/` | 32 |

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

The [TestEval frame](../../../../benchmarks/agent-effectiveness/development/testeval-pilot-v2/frame.json)
identifies a prior grader control. Rebuilding the [follow-up assignment](../../../../tools/select_testeval_tasks.py)
adds both sets of 12 tasks. Use each original program under test,
without generated tests or changes to its line endings. For SkillsBench
the [native review](../../2026-11-10/skillsbench-native-preflight/review.json)
binds the entire `dialogue-parser` task file. Repeating a task with
different guidance or another model never restores its eligibility.

## Additional IDs from older studies

The checker verifies these source files against pinned digests. It
adds 29 previously uncovered keys without opening any holdout prompt.

| Allocation | Identity rule | New keys |
|---|---|---:|
| [SkillsBench engineering](../../2026-10-02/skillsbench-engineering-partitions.json) | Use `skillsbench` and the task name for the 12 development entries. One already has a content fingerprint. Leave the 11 holdouts separate. | 11 |
| [SWE-Skills-Bench pilot](../../../../benchmarks/agent-effectiveness/development/swe-skills-pilot-v1/selection.json) | Use `swe-skills-bench` and the full `task_id` including its prefix and batch. | 12 |
| [Development candidates](../../../../benchmarks/agent-effectiveness/development/partition-manifest.json) | For each candidate, split each group at the first colon into namespace and ID. This includes issue and pull request aliases. | 6 |

Use the [offline checker](../../../../docs/muse-benchmarks.md#register-the-comparison-before-inference)
to reproduce both counts. ID exclusions alone cannot detect an assignment
whose ID and namespace have both changed. Map related sources before
registration and retain a separate overlap review.

## Limits

This check catches identical source identities. It cannot recognize
an undisclosed alias, a paraphrase or a task in pretraining. Review
overlap in source prompts, repositories, test data and related families
before committing a final study. When a new development family is added,
record the source mapping and update the inventory, its digest and replay
checks together. Keep the source tasks and model transcripts private.
