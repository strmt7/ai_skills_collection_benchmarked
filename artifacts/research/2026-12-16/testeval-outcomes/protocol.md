# TestEval sensitivity control
Use the same test identity and invocation for each independent pytest report. Run an ordinary pass, an assertion failure, an explicit skip, fixture setup and teardown errors, expected failure and both kinds of unexpected pass. Hold the passing reference fixed. A failed assertion should count once. An unexpected pass must never count as a detection. A skip, expected failure or fixture error must not count as a detection. Preserve raw XML and actual process status. Check missing and changed identities separately. No subjects or held-out data.

These eight one-case diagnostics vary test construction to exercise the parser.
For a paired check, run the identical-suite test in
`tests/test_grade_testeval_submission.py` on all supported Python versions.
It changes only the module under test. The negative control activates strict
xfail while the assertion still passes. The positive control violates the assertion.
The strict outcome used to count as detection. Its status is now inconclusive.
A non-strict unexpected pass is indistinguishable from an ordinary pass in
this JUnit output. Calibration rejects a strict unexpected pass.

Replay the archived reports with
`python artifacts/research/2026-11-25/testeval-collector-cohort/recheck.py`.
All 36 control grades across 12 public tasks reproduced the stored summary.
These checks measure grader behavior. They contain no comparative model trials.

[Pytest reference](https://docs.pytest.org/en/stable/reference/reference.html#pytest.mark.xfail)
