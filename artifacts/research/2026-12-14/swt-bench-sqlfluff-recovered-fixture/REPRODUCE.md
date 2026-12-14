# Reproduce the SWT-Bench SQLFluff fixture controls

The publisher’s test observed one failure on the starting revision and passed
the same test after the fix. An independent always-passing test passed on
both revisions and remained unresolved. Both controls completed with
zero setup errors after rebuilding the fixture. The coverage delta was
zero in both native reports. [Run record](review.json)

## Build the fixture

1. Verify the [SWT-Bench 1.3.0 source](https://github.com/logic-star-ai/SWT-Bench/tree/443e03b385089bf8bd787fb8b79fb9a49b7bfb2a0)
   and the [pinned Lite development data](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Lite/tree/6ec7bb89b9342f664a54a6e0a6ea6501d3437cc2/data)
   against the record. Select `sqlfluff__sqlfluff-1625`. Keep the complete
   publisher task record and reference test in the grading environment.
2. Run the original evaluator in an owned POSIX environment with one worker
   and a disposable, resource-limited Docker engine. Its unmodified build first
   reaches the repository's historical Python 3.9 dependency resolution.
   An unpinned request for `types-pkg_resources` fails there because the
   publisher has yanked its available files following a rename.
   [PyPI distribution](https://pypi.org/project/types-pkg-resources/0.1.3/) · [PyPA file-yanking specification](https://packaging.python.org/en/latest/specifications/file-yanking/)
3. Verify the original wheel bytes by size and SHA-256 from the run record.
   In the publisher-generated environment build context, copy that wheel into
   `/publisher-wheels/` and set the one exact historical requirement to
   `types-pkg_resources @ file:///publisher-wheels/types_pkg_resources-0.1.3-py2.py3-none-any.whl`.
   Inspect the built image and compare its package inventory with the run record.
   Record the derived image identity before assigning the publisher's expected
   environment tag inside the disposable engine. The evaluator source stays
   pinned to the original revision.

## Replay the controls

Use the original `src/main.py` with the selected local publisher record,
`--instance_ids sqlfluff__sqlfluff-1625 --max_workers 1 --cache_level env`
and a fresh run ID per prediction. Use `--predictions_path gold` for the
publisher reference. For the independent control, submit a test-only patch
adding `test/test_catalog_negative_control.py` with a single pytest test that
asserts `2 + 2 == 4`. Check the per-case report and both test logs. Match the
same test identifier across the starting and fixed revisions. Verify that
the engine, containers, and owned temporary storage have been removed.

This fixture is public development evidence. Qualify subject execution and
collection separately before comparing model conditions. Freeze the same
repository access, test feedback and budgets across conditions.
[Subject policy](../../../../docs/benchmark-subject-policy.md)
