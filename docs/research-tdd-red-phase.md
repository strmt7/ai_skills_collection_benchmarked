# Testing a meaningful failing baseline

The pinned [TDD workflow](../included/skills/by-category/testing-qa-benchmarking/selected-structure-reference/tdd-workflow-everything-claude-code/SKILL.md)
asks for a failing test before implementation but does not say to check why it
failed. A failed command alone is ambiguous: a test can fail during setup
without reaching the behavior it was supposed to check.

The independent [pytest control](../tests/test_tdd_red_phase_controls.py)
creates a passing test, a failing assertion, a fixture setup error and a skipped
test. It checks the individual structured test-case outcomes and runs the
assertion and setup cases separately. On Windows with Python 3.14.10 and
pytest 9.2.0, each separate run returned exit code 1, but one recorded a test
failure and the other a setup error. A no-match selection returned exit code 5
and contained no test cases. The [pytest exit-code reference](https://docs.pytest.org/en/stable/reference/exit-codes.html)
documents the meaning of its process exit codes; actual case outcomes still
need inspection. These observations are specific to this fixture and runner,
not a claim that every test runner uses the same exit codes or report format.

The [experimental revision](../included/improved/skills/tdd-workflow-current/SKILL.md)
asks agents to establish that the intended test ran and that its failure
demonstrates the behavior under test, where a failing baseline is practical.
It distinguishes setup failures, skips and unavailable baselines from evidence
of a reproduced defect. The original mirror and the earlier Jest-focused repair
remain unchanged. This component control tests the distinction, not whether an
agent follows the skill or performs better on a coding task.

## Can a passing test distinguish a wrong result?

In the [test-writing pilot](../artifacts/research/2026-12-26/testeval-feedback/calls.json),
no passing final test had an observed test-body call to the supplied
method. A missing observation alone cannot identify the cause. The new
guide asks the author to trace the call, compare observable results and
check what the assertion would catch.

The sort control in the same pytest file reverses only the real operation.
A substitute bypasses that operation. Equal inputs mask the change.
A length check misses the difference even with distinct inputs.
Checking order on distinct inputs catches it. The example uses a call
trace for diagnosis and visible state for correctness, consistent with
Google's guidance on [test fidelity](https://testing.googleblog.com/2024/02/increase-test-fidelity-by-avoiding-mocks.html)
and [state verification](https://testing.googleblog.com/2013/03/testing-on-toilet-testing-state-vs.html).

## Did the whole command succeed?

The [verification guide](../included/improved/skills/verification-loop-shell-status/SKILL.md)
can compare pytest exits alongside JUnit reports. In two
[local controls](../artifacts/research/2026-12-27/testing-sensitivity/controls.json)
both reports showed a single passing case. A
[`pytest_sessionfinish` hook](https://docs.pytest.org/en/stable/reference/reference.html#pytest.hookspec.pytest_sessionfinish)
set the second exit to 1 in one pair. In the other, adding a warning
under `--max-warnings=0` produced exit 6 on pytest 9.2.0. Report-only
checks retained both inventories. Supplying the exits flagged both runs.
The [regression tests](../tests/test_pytest_inventory_skill.py) also cover
an expected failing baseline and a zero exit hiding a reported error.
These controls provide no estimate of the effect on Muse.
