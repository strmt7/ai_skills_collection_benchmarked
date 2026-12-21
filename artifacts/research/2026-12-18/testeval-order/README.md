# When a passing program fails its own tests

A parameterized pytest suite used a set to select its cases. One case
populated a shared list and the other read it. Changing only the Python
hash seed put the read first. The same program then failed the same suite.

| Run | Reported order | Earlier grader | Revised grader |
| --- | --- | --- | --- |
| Reference | Seed, read | Pass | Pass |
| Same program, different seed | Read, seed | Detection | Inconclusive |
| Multiply by three instead of two | Seed, read | Detection | Detection |
| Unchanged repeat | Seed, read | Survived | Survived |

[Recorded results](controls.json) include the interpreter, pytest version,
input hashes, process status and both grades. These are local diagnostics.
The [TestEval authors](https://arxiv.org/abs/2406.04531) measure coverage.
This independent check concerns how we attribute a failure to a program change.

## Reproduce

Run the following suite in a fresh directory as `test_subject_01.py`.
Use a separate process for each invocation. Place the implementation in
`under_test.py` with the two lines `def transform(number):` and
`    return number * 2`. Change only the multiplier for the defect control.

```python
import pytest
from under_test import transform

state = []

@pytest.mark.parametrize("event", list({"seed", "read"}))
def test_flow(event):
    if event == "seed":
        state.append(transform(2))
    else:
        assert state == [4]
```

Set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and use the recorded
`PYTHONHASHSEED` for each run. Run
`python -B -m pytest -q -p no:cacheprovider --junitxml=report.xml test_subject_01.py`.
Save the XML before repeating. Compare case order, exit status, and program
bytes. Set iteration order can vary between runtimes. Confirm both orders
occur before drawing a conclusion.

From the collection root, run `python -m pytest tests/test_grade_testeval_submission.py tests/test_collect_testeval_submission.py`
to check both frozen plans and sealed submissions. Replay the 36 historical
controls using `python artifacts/research/2026-11-25/testeval-collector-cohort/recheck.py`.
The original publisher metrics remain unchanged. Matching JUnit order
cannot establish that a failure was caused by the intended defect.
