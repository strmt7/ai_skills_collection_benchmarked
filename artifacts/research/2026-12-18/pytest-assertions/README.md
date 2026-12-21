# A passing test can miss an empty result

A lookup for one existing order must return exactly one total. Zero is
valid. The experiment keeps the test ID fixed and runs three checks against
a correct result and two incorrect ones.

| Check | One zero | Empty list | Two zeros |
| --- | --- | --- | --- |
| Check each returned total | Pass | Pass | Pass |
| Require a nonempty result and check every total | Pass | Fail | Pass |
| Compare the result with `[0]` | Pass | Fail | Fail |

The loop never reaches its assertion on an empty list. Checking the values
alone also accepts duplicates. Choose the comparison from the contract.
For unordered results where repetition matters, compare counts.

The same files exercise the split-suite checker. The loop and the exact
comparison have identical node IDs. ID-only comparison accepts them as a
match. With `--with-sources`, the checker reports a changed test file. It
does not determine which assertion is correct or whether shared dependencies
changed. The test file for each check remains identical across the three
implementations.

## Reproduce

From the checkout root in the project test environment, run

```sh
python -I -B artifacts/research/2026-12-18/pytest-assertions/probe.py
```

Compare the output with [the recorded matrix](matrix.json). The probe runs
each variant in a fresh interpreter, disables external plugin autoloading
and uses plain assertions to verify the failure type. Temporary projects
are removed on exit. These are execution and selection controls. No model
was evaluated.
