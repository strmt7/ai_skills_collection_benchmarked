---
name: pytest-split-coverage
description: Audit a pytest suite split by markers, directories or CI jobs. Compare selected test IDs before checking what each job actually ran.
compatibility: Needs access to suite configuration and pytest collection for each selection. Verifying execution also requires results from the real jobs.
license: AGPL-3.0
metadata:
  source: ZMB-UZH/omero-docker-extended
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
  modified: "2026-12-28"
---

# Check a split pytest suite

Use `compare-selections` when the jobs should cover one suite exactly
once. Report the exact missing, repeated and unexpected IDs. Compare
platforms, dependency profiles and intentional repeats separately.
If two jobs overlap by design, document which cases should repeat
before interpreting the report.

Decide whether you are checking selection or execution. Matching
inventories cannot show that a job started, finished or exercised its
assertions. Without job results, stop at the selection finding.

## Establish the reference

List the intended test roots and one or more known case IDs per component
before collecting anything. Pin the source revision, interpreter, dependencies,
configuration and working directory. Check `testpaths`, ignore rules and
job defaults. A file excluded before pytest discovers it can be absent from
every list. Compare the reference with your independent inventory.

Use `reference` for the expected suite. It rejects reported deselections
and changes to the collected IDs, even when a plugin silently removes a case.
Place `--require 'tests/test_orders.py::test_total'` before the output
path to require an exact ID, including any parameter suffix. Repeat the
option for independent cases from other components. Choose these from the
suite contract or a verified earlier inventory. Copying names from this
run would miss the same omissions. Only named cases are protected against
pre-discovery exclusions.

Use `capture` for jobs with intentional filters. Both commands reject skipped
or failed collectors and use a temporary bytecode cache. If a module skips
because a dependency is missing, qualify the intended environment or define
a separate scope. Keep the missing check visible.

Check that collection actually finished. A plugin can call
`pytest.exit(..., returncode=0)` before all filters run. The checker
records the selected items at the start of `pytest_runtestloop`, which
pytest reaches after collection even with `--collect-only`. It refuses
to write an inventory if that hook never runs. A session cleanup hook
can change the item list later, so reading it at shutdown can misreport
what the job selected.

## Compare selections

Use the project's Python with pytest installed. Set `checker` to the path of
[scripts/partition.py](scripts/partition.py) in this skill. Use new paths in
a temporary directory outside the suite. For example, in a POSIX shell with
`out` set to that directory, for a suite with an `integration` marker, run

```sh
python "$checker" reference --with-sources "$out/all.json" -- tests &&
python "$checker" capture --with-sources "$out/unit.json" -- tests -m "not integration" &&
python "$checker" capture --with-sources "$out/service.json" -- tests -m integration &&
python "$checker" check "$out/all.json" "$out/unit.json" "$out/service.json"
```

Substitute the real selection arguments. Each capture starts a new process and
uses pytest's collection hooks. Collection imports project code. Use a trusted,
isolated checkout. Confirm the capture uses the same import path and plugins as
CI. Stop on any failed or empty capture. Collect each job independently.
The checker rejects a job pointing to the reference file. It cannot tell
a copied reference from a genuinely identical selection.

Filters may drop cases from a job or reorder them. If a plugin replaces
items or changes their IDs or paths after collection, the checker stops.
Two cases in one file can trade IDs without changing the ID list or file
hash. Inspect the plugin and verify the actual cases before combining jobs.

Use `--with-sources` on every capture when jobs run in separate checkouts.
The checker hashes each test file when its collector starts and rechecks
selected files after pytest returns. It refuses to write a capture if a
selected file changed or lacks an initial snapshot. A successful capture
pairs each ID with the SHA-256 of its file.
A changed assertion can keep the same ID. Inspect `changed_sources` before
combining results. Even a line-ending change affects every selected case
in that file. Keep the checkout stable. Two snapshots cannot detect a change
that was reverted between reads or made before collection. Shared fixtures,
dependencies and the implementation under test still need separate checks.

Without the flag, all captures must be plain ID lists. Both modes compare
complete node IDs, including parameter IDs. Review
`missing`, `unexpected` and `overlap` separately. Equal totals can hide both
a dropped case and a duplicate. If IDs vary between runs, fix unstable
parameter labels or environment-dependent collection before adjusting filters.

## Verify execution

Capture the source revision, interpreter, import location and build identity
for each job. Equal node IDs can describe different implementations. If
workers reuse an environment across builds, check a changed behavior on
each worker before combining their outcomes. Keep results from different
builds separate.

Run each real job with its normal runner. Reconcile executed IDs and outcomes
with the intended selections. Report skips, expected failures, unexpected
passes, retries, setup and teardown errors, and unavailable jobs. A collection
match establishes selection only. Syntax checks can locate parsing errors when
dependencies are missing, but leave execution unverified.
