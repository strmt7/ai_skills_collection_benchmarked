# Read coverage and benchmark results

Use the Codecov badge to inspect exercised lines and branches in this
collection's Python tooling under `tools/`. Use the separate evidence records
for skill packaging, component behavior and evaluated tasks.

| Evidence | Measured scope | Where to read it |
| --- | --- | --- |
| Python tooling coverage | Lines and branches exercised by the measured pytest run | [Coverage producer](../tools/record_coverage_shard.py) and [coverage policy](../.github/codecov.yml) |
| Catalog and source checks | Locked source identity, packaging, links and generated artifacts | [Development checks](development.md#run-validation) |
| Component controls | Native examples and failure cases exercised against a declared contract | [Frontend controls](../benchmarks/component-controls/frontend/README.md) and [API/backend controls](../benchmarks/component-controls/backend/README.md) |
| Independent agent trials | Task outcomes from the recorded model, budget and execution environment | [Benchmark results](benchmark-results.md) and [trial protocol](agent-trial-protocol.md) |

## Interpret incomplete trial outcomes

Multi-task reports leave the measured mean unavailable when any planned
attempt is unscored. They can still show hypothetical bounds for the
equal-task-weighted pass-rate difference. In each extreme case, assign an
unscored attempt a pass or failure while retaining all planned attempts in
the denominator. The chart labels the resulting sensitivity range.
Interpret it as a range under extreme assignments. Task selection, model
identity and grading authenticity require separate evidence. An invalid-scope
attempt may require correcting the experiment before assigning a binary
outcome. [Trial protocol](agent-trial-protocol.md) · [Missing-data sensitivity analysis](https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-10)

## Verify the hosted measurement

The producer checks raw Python source bytes against the committed Git blobs
before and after pytest. A passing measurement writes `coverage.xml` and a
receipt with the commit, matrix lane, report SHA-256 and source SHA-256 values.
The collector verifies the committed sources once and reuses their hashes
and line bounds across all lanes. Each report still has its own location,
source, measured line and total checks.
It stages the bundle receipt before replacing the output. It emits upload
paths after validation and successful receipt handling.
[Collector controls](../artifacts/research/2026-12-02/coverage-receipt-replacement/controls.json) · [Hosted evidence](development-history.md#integration-evidence)

Codecov merges the verified reports under `python_tooling` with carryforward
disabled. The upload uses GitHub OIDC, a pinned action and CLI, and explicit
report paths. Upload failures fail the measured job. The project status
compares against the base commit at zero tolerance, the 90% patch target is
informational, and the full measured suite enforces a 45% floor. If a badge
or report is missing, use that commit's workflow and retained receipts to
verify the result. [Codecov configuration](../.github/codecov.yml) · [Offline validation](../.github/workflows/offline-validation.yml)

## Run tests with coverage

Activate the locked development environment, keep the tracked `tools/`
sources at the commit being measured and choose a fresh output directory.
Use the same producer as CI. `--lane` labels the receipt. Put pytest options
after `--pytest-args`.

```sh
python tools/record_coverage_shard.py --directory .venv/reports/coverage-local \
  --lane coverage-local --pytest-args -q -n 0
```

A successful run writes the XML and producer receipt to the chosen directory.
Give the report directory the same name as its lane when you want to check it
with the collector. Pass the parent directory and declare the exact lane.

```sh
python tools/validate_coverage_bundle.py --directory .venv/reports \
  --expected-reports 1 --expected-lanes coverage-local \
  --output .venv/reports/local-coverage-bundle.json
```

Use a dedicated parent directory if it already contains other coverage lanes.
Add `--check` to verify a previously written bundle. To replay archived reports
while staying on the current checkout, pass `--revision` with the commit recorded
in their producer receipts. The collector reads the source bytes from that Git
commit. Use the checked-out revision for `--github-output`.

For a partial archived run, declare the exact available lanes and keep the
failed job receipts. Complete hosted coverage requires every configured lane.
If pytest fails, the producer returns its exit status and leaves the available
local artifacts for diagnosis. Use a focused test path or node ID with
`python -m pytest -q -n 0` when checking a change without producing coverage.
[Locked setup](development.md#set-up-validation-from-a-fresh-clone) · [Documentation research](documentation-guide.md)

The packaging tests create the committed sample once per pytest worker. Each
case receives its own copy of the worktree and Git objects. This preserves the
checks that export reads committed bytes when the local draft differs.
[Packaging tests](../tests/test_package_skills.py)
