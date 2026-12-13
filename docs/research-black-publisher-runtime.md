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

## Original Pytest framework baseline

The unchanged original verifier also ran through normal Pytest collection
and execution independently in both retained CPU runtime variants. Each
collected the same 19 cases and reported 19 expected failures on the
pristine source, with no collection errors or skips. The original 456
source blobs and modes matched before and after execution. Nested Pytest
reached the missing baseline test in both variants. Mypy was unavailable
in the base variant and reported the missing baseline module in the
locked Mypy variation. These are baseline diagnostics with zero counted
model attempts. They do not admit publisher-runtime equivalence.
[Framework controls](../artifacts/research/2026-12-05/cpu-release-handoff-census/controls.json)

## Windows capture and Linux grading

The Windows collector captured all 456 files from the pinned Black checkout.
The Linux grader restored those bytes and ran the unchanged publisher
verifier. The original Pytest inventory, JUnit, console and separate publisher
scorer agreed on 19 expected failures and zero errors or skips in both the
pinned image and locked dependency profiles.

The dependency control found that the verifier's child commands originally
used the image's Python even when the parent ran in a private environment.
The controller now uses the private environment for both. The locked profile
also installs a Black wheel built offline from the pinned commit. Two clean
builds reproduced the wheel from the earlier Linux control, including its
generated version module. The grader still imports Black from the restored
checkout and verifies the version module against the wheel.

Two independent tests verified that a child Python process formats code
with the restored Black source and that Mypy distinguishes valid code from
an invalid return type. This run made zero model requests.
[Native evaluator evidence](../artifacts/research/2026-12-13/black-windows-evaluator/controls.json)

## Reference submission and workspace capacity

The valid reference exposed a Mypy cache failure during the type-checking
case. The Linux repository mount reached its 16 MiB limit during the SQLite
write. The controller now accepts an explicit repository capacity within
the existing combined memory budget.

With a 64 MiB mount and the same dependency versions, the original
evaluator and scorer passed the reference on all 19 checks. They rejected
the exact-fit boundary mutant on eight checks and the pristine checkout
on all 19. The reference was independently checked against the public
task contract across 50,625 state transitions. Its Mypy command and 12 unit
tests also passed under the locked Windows Python profile.
[Reference and capacity controls](../artifacts/research/2026-12-13/black-workspace-qualification/controls.json)

## Restricted Windows subject

The native Windows runner installed the 16 hash-pinned wheels, imported
Black from the restored source, and verified the version module supplied by
the reproducibly built Black wheel. Mypy and all 12 reference tests passed
inside the restricted subject shell.

The anonymous development profile passed 17 context checks and all 11
boundary controls. It retained the Linux verifier's 19/19 reference and
0/19 pristine grades. The independent boundary mutant scored 11/19. The
controller withheld scores on each interrupted or incomplete run. A fresh
reference run through the public controller matched the 19/19 grade.

All of these runs used scripted calibration. The official signed-in
context and matched model comparisons remain open.
[Native subject evidence](../artifacts/research/2026-12-13/black-native-subject/controls.json)

Before counting any attempt, verify the complete execution boundary and
dependency graph on the selected host. Record the exact Mypy graph and any
publisher-runtime variation. Use the same admitted environment across
conditions and verify that the subject context and the independent verifier
receive their declared inputs.
[Benchmark-subject policy](benchmark-subject-policy.md) · [Readiness plan](improvement-plan.md)
