# Which test recovered?

Choose a regression case before editing. A suite can go from failing
to passing while that case was green throughout. A setup error can
also disappear without exercising the reported defect.

Use the [verification guide](../../../../included/improved/skills/verification-loop-shell-status/SKILL.md)
to compare two single-suite pytest JUnit reports. Add the exact JUnit
class and test name to the command. Repeat `--require-fix` to check
multiple cases. Pass the original [pytest exit codes](https://docs.pytest.org/en/stable/reference/exit-codes.html).

```sh
uv run --no-project --script scripts/compare_pytest.py before.xml after.xml \
  --exit-codes "$before" "$after" --require-fix test_behavior 'test_lookup[0]'
```

Run it from the installed skill directory. Keep sensitive test IDs
private. Use an isolated Python environment with defusedxml if uv
is unavailable. The report omits case names unless requested.

## Results on real pytest reports

We kept the test body fixed across nine runs of a three-case fixture.
The function should return its input for 0, 1 and 2. We selected the
zero case and varied the implementation or test setup. We compared
the reports in four package layouts. All eight decisions agreed.

| Before | After | Named failure to pass | Overall |
| --- | --- | --- | --- |
| Zero case fails | All pass | Yes | Retained |
| Zero case fails | Another case breaks | Yes | Review |
| Another case fails | All pass | No | Review |
| All pass | All pass | No | Review |
| Setup error | All pass | No | Review |
| Skip | All pass | No | Review |
| Expected failure | All pass | No | Review |
| Strict unexpected pass | All pass | No | Review |

[Recorded comparisons](controls.json) · [Regression tests](../../../../tests/test_pytest_inventory_skill.py)

In the ninth run an unexpected pass with strictness disabled looked
like an ordinary pass in XML. With strictness enabled, pytest reported
a failure with the explicit `[XPASS(strict)]` marker. The comparator
recognizes that marker and still reports an unsuccessful final run.
Inspect the [expected failure policy](https://docs.pytest.org/en/stable/how-to/skipping.html)
and the actual assertion. Test identities alone cannot prove that the
test, inputs, fixture or code under test remained unchanged.

## Why the guides changed

In the [earlier paired review](../muse-review/README.md) all six submitted
patches passed targeted ordinary tests, yet four failed independent grading.
The new [test-driven guide](../../../../included/improved/skills/tdd-workflow-current/SKILL.md)
asks the reviewer to check the reported input and a working neighbor
before accepting an edit. When a suite misses a defect, an authorized
direct call can expose it without changing tests.

[PatchDiff](https://arxiv.org/abs/2503.15223) found behavioral differences
even in patches that passed existing tests. [iFix](https://arxiv.org/abs/2503.00618)
studied comparing runtime values to understand candidate patches.
[Research comparing fixes for the same issue](https://arxiv.org/abs/2612.23351)
also found differences in maintainability after the tests passed.
These findings motivate separate checks of behavior, regression and
the delivered diff. The new revisions remain experimental. The
comparisons here test the helper and package delivery only.
