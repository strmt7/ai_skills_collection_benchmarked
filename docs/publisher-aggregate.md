# Verify an ordered publisher aggregate

Use this check to reconcile an original SWE-Skills-Bench result with the
native build and test outputs for one reconstructed submission. For a new run,
request native replay and supply the receipt digest recorded independently
by the controller.

```sh
python tools/verify_swe_skills_bench_aggregate.py \
  --evidence "$evidence_dir" --task "$task_id" \
  --receipt-sha256 "$recorded_receipt_sha256" --require-native
```

Exit code 0 means the evidence agrees with the publisher's aggregate. Read
`summary.overall_status` and `summary.overall_score` to see how the submission
performed. A verified failure is still a failure. Add `--details` for the
ordered verdicts. Incomplete or inconsistent evidence exits 1.

The publisher averages enabled stages in configured order, rounds to three
decimal places and requires every stage to pass for an overall pass. An
ordinary build failure or a verified build timeout can contribute zero.
A pytest timeout leaves the aggregate unverified.

## Collect the evidence

Use the task and evaluator order from the
[frozen cohort](../artifacts/research/2026-12-01/publisher-cohort-status/cohort-report.json).
Freeze each inventory before execution. Retain the exact submission manifest,
v1 handoff result, per-stage publisher verdicts and final modular evaluator
summary. Keep the task ID and the handoff digest with each launch.

The controller constructs one `NativeStage` per enabled evaluator. Pass the
launch task ID, launch reconstruction SHA-256, frozen inventory SHA-256,
original publisher verdict bytes and the following mapping of names to bytes.

| Stage | Required files |
| --- | --- |
| Build | `inventory.json`, `execution.json`, `stdout.native`, `stderr.native` |
| Unit test | `inventory.json`, `execution.json`, `console.native`, `pytest.xml.native` |

For a build, keep the [complete execution record](benchmark-build-results.md)
and preserve empty output streams. For pytest, use a version 2
[test inventory](../tools/verify_swe_skills_bench_pytest_result.py) and record
exactly the integer `exit_code` and boolean `timed_out` in `execution.json`.
Take both from the actual process observation. Never infer them from test counts.

Call the [controller API](../tools/verify_swe_skills_bench_aggregate.py) in a
private directory after execution stops. Use a fresh output name.

```python
from verify_swe_skills_bench_aggregate import assemble

result = assemble(
    output, cohort, task_id,
    submission=manifest_bytes,
    reconstruction=handoff_bytes,
    stages=observations_in_execution_order,
    summary=publisher_aggregate_bytes,
)
recorded_receipt_sha256 = result["receipt_sha256"]
```

The assembler checks inventory and reconstruction identities, runs both
applicable stage verifiers and reconciles the submitted aggregate before
renaming its temporary output. It refuses to replace an existing result.
Keep the returned digest separately from the evidence directory.

## Interpret historical results

Version 2 receipts bind the raw stage files in `native_sha256`. Every replay
reads those files and recomputes admissions. Version 1 receipts bind saved
`admission.json` files. Omit `--require-native` only for historical comparison
and check `native_stages_replayed` before using a result. A historical receipt
can still verify after unrelated changes to unbound raw outputs.

The controller remains responsible for runtime identity, execution order,
the frozen inputs and the actual tree used at launch. Replay cannot prove
where an output came from or qualify a model trial by itself.

[Native controls](../artifacts/research/2026-12-01/publisher-aggregate/review.json) · [Replay evidence](../artifacts/research/2026-12-15/native-aggregate-replay/review.json) · [Implementation handoff](development-status.md)
