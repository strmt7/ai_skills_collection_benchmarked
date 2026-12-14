# Reproduce the bounded search controls

Use a private working directory and an isolated Python environment. The
recorded run used CPython 3.14.10, Hypothesis 6.173.3 and pytest 9.2.0 on
Windows. Copy this directory's `controls.py` and save the complete
[bounded search example](../../../../included/improved/skills/property-testing-current/references/controls.md#bounded-search)
as `test_boundary.py` beside it. Preserve LF endings and a final newline to
match the example hash in `review.json`.

Run both commands from that directory.

```sh
python -m pytest -q test_boundary.py
python controls.py
```

The first command checks the public function. The second runs the fixed
examples and deterministic generation separately. Each phase starts with
the real implementation, then injects one fault at a time. An assertion
must fail after a call. A surviving fault yields exit status 1 after the
report. Setup, collection and unexpected runtime errors invalidate the run.

For the independent probe control, replace the entire four-line branch
starting with `if lo < hi and draw(st.booleans()):` with the single statement
`probe = draw(key)` at the same indentation as the `if`. Repeat both commands.
The public function still passed. The generated inputs missed the right bias
fault in the recorded run, so the second command returned 1.

Call counts include any replay by Hypothesis. Generation uses a budget of
100 examples, no example database and no shrinking. The two strategies can
consume different draws. Counts can change across versions. These checks
exercise one illustration and provide no estimate of agent performance.
