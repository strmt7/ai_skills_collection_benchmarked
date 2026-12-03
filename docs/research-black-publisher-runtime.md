# Black publisher runtime controls

The Mypy cohort task uses the pinned Black checkout at `8dcc4865`.
The CPU replay verified all 456 Git blobs and used the original verifier from
the pinned publisher revision. The source checkout came directly from Git
objects to retain the literal placeholder in `.git_archival.txt`.
[Black source](https://github.com/psf/black/tree/8dcc4865c8f9a2769411db5638927696172cdf75) · [Runtime controls](../artifacts/research/2026-12-03/black-publisher-runtime/controls.json)

## Publisher interpreter and test packages

The publisher layers provided Ubuntu Python 3.12.3, glibc 2.39 and Pytest 9.0.2.
Five package metadata digests matched the archived Python tool layer. The
isolated launcher used the selected publisher files, read-only source mounts
and a private temporary directory. Its dependency smoke test passed with
networking disabled.
[Layer and interpreter receipts](../artifacts/research/2026-12-03/black-publisher-runtime/controls.json) · [Previous source and formatter controls](../artifacts/research/2026-12-03/gitlab-source-handoff/controls.json)

The controller called the 19 unchanged verifier methods serially on the
pristine checkout. The expected exercise artifacts were absent. Nested Pytest
reported the missing test file, and the selected publisher components also
reported that Mypy was unavailable. These observations add zero counted
cohort attempts.
[Original baseline control](../artifacts/research/2026-12-03/black-publisher-runtime/controls.json)

## Locked Mypy variation

A second runtime added Mypy 2.4.1 and its five hash-locked dependencies from
the collection's development lock. Mypy passed an independent clean fixture
and rejected an invalid return type using Black's project configuration.
The original Mypy method then reported the expected missing source file
on the pristine checkout. Native Pytest still reached the missing
exercise test. The runtime variation uses the same archived interpreter,
library subset, verifier bytes and Git source.
[Mypy lock and controls](../artifacts/research/2026-12-03/black-publisher-runtime/controls.json)

Before counting any attempt, verify the complete execution boundary and
dependency graph on the selected host. Record the exact Mypy graph and any
publisher-runtime variation. Use the same admitted environment across
conditions and verify that the subject context and the independent verifier
receive their declared inputs.
[Benchmark-subject policy](benchmark-subject-policy.md) · [Readiness plan](improvement-plan.md)
