---
name: pytest-required-cases
description: Use when repairing Python tests or verifying a regression in pytest. Exercise the real caller, isolate dependencies and check that every required case actually ran.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Verifying a Python regression with pytest

Read the repository instructions and `docs/agent-tools.md`. Apply Caveman for
every task, CocoIndex Code before broad navigation, and Crawl4AI for web
research. Keep the required execution evidence.

## Reproduce through the caller

Pin the smallest failing input and its expected public result. Run the exact
case and inspect the failing line. Import errors, missing fixtures and empty
collection leave the behavior untested. Keep the original assertion while
you isolate the cause.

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

## Verify the required cases

From the target project's pytest root, copy exact node IDs from
`python -m pytest --collect-only -q`. Include parameter suffixes.
In the project's test environment, run the
[execution check](scripts/require_cases.py) with pytest options after `--`.

```sh
python path/to/scripts/require_cases.py 'tests/test_service.py::test_zero_balance' -- -q
```

The check requires one passed setup, call and teardown per requested ID.
It rejects missing reports, skips, reported expected failures, unexpected
passes and `--runxfail`. Use a normal serial run with importable project
modules. Plugins that alter phases, reruns and subtests can change reporting.
A clean execution still needs a meaningful assertion. Confirm the test
fails for the original defect, passes after the fix and remains green in
the project's normal suite. Report any required case that could not run.
