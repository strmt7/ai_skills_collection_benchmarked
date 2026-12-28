---
name: pytest-required-cases
description: Verify a Python regression with pytest. Check that the real caller ran and every required case reached the intended assertion.
compatibility: Needs the project source, its tests and a working pytest environment. Use the included case checker with the project interpreter.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
  modified: "2026-12-28"
---

# Verifying a Python regression with pytest

Use `verify-cases` to check whether every required case reached the
intended assertion. Report missing, skipped and failed cases separately.
Without edit permission, use the existing tests and describe any
assertion you would add. Do not claim that a proposed check ran.

## Reproduce through the caller

Start with a case ID and the public behavior that would make it fail.
If the case is parameterized, identify which input should reach which
assertion. A sibling case can pass while that input never runs.

Pin the smallest failing input and its expected public result. Run the exact
case and inspect the failing line. Import errors, missing fixtures and empty
collection leave the behavior untested. Keep the original assertion while
you isolate the cause.

## Make the assertion fail for the right reason

If a lookup must return exactly one zero total, a loop that checks each
total can pass without checking anything. A nonempty check still accepts
duplicates. Assert the complete result, such as `assert totals == [0]`.
For unordered results with meaningful repeats, compare counts. If the
contract distinguishes zero from a boolean, check the type too.

Try a missing result and a duplicate in separate runs. Keep the test
unchanged and confirm that each failure reaches the intended assertion.
If a prerequisite is absent, fail explicitly or report a skip according
to the suite policy. An early return can turn an untested branch green.

### Check what a repair still detects

For one ordinary test, run this command on a known good build and again
with one isolated defect in the product. Keep the test, fixtures, seed
and environment fixed. Record the expected assertion line in advance.

```sh
python path/to/scripts/require_cases.py --witness 'tests/test_service.py::test_zero_balance' -- -q
```

Match the node ID and SHA-256 on both `Witness` lines. Look for a pass
with exit 0 followed by an assertion at the intended line with exit 1.
Inspect the traceback and actual values. An exception in a helper, a
missing line or a changed digest leaves detection unverified. Even a helper
in the test file can fail at its own assertion. For an ordinary Python
test the checker compares the failing frame with the test callable's code
object. A wrapper that calls another function can leave the witness
inconclusive. The digest covers the test file only. A passing run alone
cannot prove the assertion ran.

Repeat for each defect before and after the repair. Report lost detections
even if new ones keep the total unchanged. Restore the good build and run
the complete file and normal suite.

## Verify which code ran

Start a new process after each edit. Repeated calls to `pytest.main()`
can retain imported modules. Even a fresh interpreter can reuse bytecode
when a replacement file has the same size and timestamp. The checker below
uses a temporary bytecode cache for collection and imports. It cannot
replace an already imported module, a stale installed wheel or a native
extension. If the result contradicts the edit, check the loaded module's
path and compare its behavior with the intended build before changing the test.

## Put the double at the lookup site

If `service` imports `Connection` directly, patch `service.Connection`.
If it imports a module, follow the attribute the caller resolves. Prefer
injection when available. Configure the instance returned by the constructor,
then call production code. Here the contract requires one connection for
each lookup and distinguishes a zero balance from a missing account.

```python
from unittest.mock import patch

import service


def test_zero_balance():
    with patch.object(service, "Connection", autospec=True) as connect:
        connect.return_value.lookup.return_value = {"balance": 0}
        assert service.balance("alice") == 0
        connect.assert_called_once_with()
        connect.return_value.lookup.assert_called_once_with("alice")
```

Adapt this sketch to the real interface. A mock cannot establish that the
actual driver accepts a query. Cover that boundary with a disposable
integration fixture when the change depends on it.

## Contain state even when setup fails

Use `tmp_path` for files and `monkeypatch` for scoped configuration.
Register cleanup immediately after acquiring each resource. A teardown
after `yield` is never reached if setup fails before yielding. Separate
acquisitions into fixtures or use an `ExitStack`. Verify isolation with a
second independent read after teardown, especially if application code
commits transactions.

Pytest passes parameter values through without copying them. Reusing one
dictionary across a parameter grid can carry a mutation into the next
case. Even a shallow copy shares nested containers. Parameterize immutable
inputs and build the record inside each test or fixture. For example,
pass a tuple of integer amounts and construct a fresh list from it per
case. Confirm the affected case runs alone and in both orders with its
neighbor. Use the collected IDs to verify which order actually ran.

## Verify the required cases

Use the same unoptimized interpreter for the failing and passing runs.
Remove `-O`, `-OO` or `PYTHONOPTIMIZE` from the test invocation. Python can
discard assertions in imported helpers even when pytest rewrites assertions
in the test module. The execution check refuses optimized Python before
collecting tests.

Before editing, save the IDs of cases that must survive the change.
From the target project's pytest root, check exact node IDs with
`python -m pytest --collect-only -q`. Include parameter suffixes.
In the project's test environment, run the
[execution check](scripts/require_cases.py) with pytest options after `--`.

```sh
python path/to/scripts/require_cases.py 'tests/test_service.py::test_zero_balance' -- -q
```

After a focused fix, run the complete file unchanged. A passing fragment
can hide failures in neighboring tests. Pass the original required IDs so
deleting or renaming a regression cannot silently turn the run green.

```sh
python path/to/scripts/require_cases.py --whole-file 'tests/test_service.py::test_zero_balance' -- -q
```

This strict mode runs each named file once. Every named ID and every
collected case must pass. Remove selection filters and declare native
subtests for all affected parents. Report intentional skips separately.
Cases excluded before discovery need an independently recorded ID.
Run the project's normal suite as well. If the file passes, check that
the assertion still catches the original defect.

The check requires one passed setup, call and teardown per requested ID.
It checks the collected item, ID and path at entry to the call hook and
again on exit. For Python functions it also compares callable identity.
This catches a passing substitute under the original ID. If a plugin
intentionally replaces tests, inspect the replacement and verify it
separately. These observations cannot detect a change reversed between
checks or establish which branches ran.
It rejects missing reports, skips, reported expected failures, unexpected
passes and `--runxfail`. The private bytecode cache covers this process
only. If project settings or `PYTEST_ADDOPTS` enable pytest-xdist, the
checker stops before collection. Add `-n0` after `--` for this check.
Keep the project's normal parallel suite as a separate gate.

For native pytest subtests, declare the expected count from the case
contract before running the test. Repeat the option for each parent.

```sh
case_id='tests/test_service.py::test_accounts'
python path/to/scripts/require_cases.py "$case_id" --expect-subtests "$case_id" 3 -- -q
```

The checker counts native `pytest.SubtestReport` results separately from
the parent call. An empty loop, a skipped subtest, an unexpected count or
an undeclared subtest fails the check. Without an explicit count, an empty
loop is indistinguishable from an ordinary test.

Two passes for the same account can hide a missing account. When identity
matters, prefer parameterized tests with distinct IDs. For native subtests,
set `with subtests.test(msg=account.state):` using a stable, unique label
from each actual input. Declare the expected labels independently.

```sh
python path/to/scripts/require_cases.py "$case_id" --expect-label "$case_id" open --expect-label "$case_id" closed -- -q
```

Use labels instead of a count for that parent. Each exact message must
appear once, in any order, with no extras. The checker cannot verify that
a message describes the input, so inspect the binding and the assertion.

A clean execution still needs a meaningful assertion. Confirm the test
fails for the original defect, passes after the fix and remains green in
the project's normal suite. Report any required case that could not run.
