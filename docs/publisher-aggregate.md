# Verify an ordered publisher aggregate

Use this check after the native stage verifiers have admitted every enabled
stage for one reconstructed submission. The original SWE-Skills-Bench
publisher averages the stage scores in configured order, rounds to three
decimal places, and marks the aggregate passed if every stage passes.
An ordinary build failure or a build timeout can contribute a score of zero
after native verification. A missing, unverified, or differently bound stage
blocks aggregate verification.

- Find the task, configuration digest, and original stage order in the
  [frozen cohort report](../artifacts/research/2026-12-01/publisher-cohort-status/cohort-report.json).
- Preserve the exact `submission.json` and `reconstruction.json` from the
  admitted native capture and v1 handoff. The reconstruction receipt carries
  the archive digest and the completed submission identity.
- Preserve `publisher-aggregate.json` from the original modular evaluator.
  Place each publisher stage verdict and corresponding independent admission
  in `stage-1/publisher.json`, `stage-1/admission.json`, and subsequent numbered
  directories in the declared order.
- Have the owning controller write `receipt.json` after it verifies the shared
  reconstructed tree and each stage. Retain the receipt's SHA-256 independently
  of the evidence directory. The aggregate validator uses this recorded digest
  to bind the evidence from the same submission.
  [Build verification](benchmark-build-results.md) · [Pytest verifier](../tools/verify_swe_skills_bench_pytest_result.py)

| Receipt fields | Value |
| --- | --- |
| `schema_version` | Integer `1` |
| `task_id`, `source_commit`, `publisher_revision`, `publisher_config_sha256` | The frozen cohort identities |
| `submission_sha256`, `reconstruction_sha256`, `summary_sha256` | SHA-256 of the three top-level evidence files |
| `stages` | One ordered record per enabled evaluator, with `level`, `method`, `reconstruction_sha256`, `publisher_sha256`, and `admission_sha256` |

```sh
python tools/verify_swe_skills_bench_aggregate.py \
  --evidence "$evidence_dir" --task "$task_id" \
  --receipt-sha256 "$recorded_receipt_sha256"
```

Exit code 0 and `publisher_aggregate_verified` mean that the original aggregate
agrees with the sealed stage evidence. The JSON retains the aggregate's own
`overall_status` and `overall_score`. Add `--details` to return each full verdict
with its native summary. Inconsistent or incomplete evidence exits 1.

The standalone verifier assumes the controller already qualified the exact
publisher runtime, evaluator commands, execution order, and submission tree.
The retained CPU controls cover local compilation, pytest, build failure,
timeout, fractional scores, and an intentionally disabled stage. Complete
original project execution and counted trials have separate admission gates.
[Source-bound native controls](../artifacts/research/2026-12-01/publisher-aggregate/review.json) · [Implementation handoff](development-status.md)
