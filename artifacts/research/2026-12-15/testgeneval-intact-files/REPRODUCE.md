# Running the complete generated files

All 32 submissions failed when run unchanged. The two earlier comparisons
used the same four public tasks. Eight files appear in both comparisons, so
these are 24 distinct predictions. The [user guide](../../../../docs/testgeneval.md)
explains how a rebuilt suite can pass when its source file fails.

| Comparison | Intact passes | Collection errors | Files with failing calls | Passed calls | Failed calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Property guidance](../../2026-12-14/testgeneval-property-guidance-revision/REPRODUCE.md) | 0/16 | 4 | 12 | 509 | 124 |
| [Contract guidance](../../2026-12-14/testgeneval-contract-guidance/REPRODUCE.md) | 0/16 | 6 | 10 | 407 | 89 |

All ten collection failures involved uncompilable files. All 22 other
files had at least one passing and one failing test. An intact pass required
a zero exit, at least one passing call and no failing phase. A clean run
additionally required every selected item to pass without exclusions.
Neither threshold was met. Counting calls would give long files more weight.

## Check the records offline

From a checkout with Python 3.11–3.14, run either command. No downloaded
model, container daemon or network connection is needed for verification.

```sh
python tools/validate_intact_test_runs.py --check
python tools/validate_intact_test_runs.py --check --json
```

The [verifier](../../../../tools/validate_intact_test_runs.py) checks the
original studies, rebuilds the exact input packets and compares their hashes
to the staging acknowledgements. It checks the label, import location, test
file digest, external process exit, pytest terminal summary, phase counts
and cleanup. It reads the [native archive](native.zip) without extracting or
executing code. A successful verification means the observations agree.
Individual file outcomes are under `attempts`.

The [schedule](schedule.json) fixes the order, controls, task revisions and
file digests before intact execution. The original model responses and
publisher results were already known. This is a retrospective diagnostic
on development data. It changes no publisher score. There was no new model
call, instruction selection or independent test of generalization.

## Execution method

Each project used the Linux amd64 image digest in the schedule. The four
budget studies supply the project patch, test path and source blob identities
in their archived `protocol/` files. For each image the controller first
ran separate passing, mixed, malformed and empty files. All 16 controls
produced the expected [pytest exits](https://docs.pytest.org/en/stable/reference/exit-codes.html)
and phase counts. The mixed control also checked the failing line.

Each of the 48 runs used a fresh [container lease](../../../../tools/_native_benchmark_runtime.py)
with networking disabled, a read-only root, two CPUs, 1,536 MiB memory,
96 processes and a 190-second lease. Ephemeral storage included 128 MiB
for temporary files and 256 MiB for the project. The controller staged only
the five files reconstructed by the verifier. The [in-container program](inside.py)
checked out the base revision, applied the project patch and checked the
source blobs. It wrote the complete extracted prediction at the original
test path and ran the image's pytest with the archived observer. It checked
the prediction and project bytes again after the run. The inner process
had 90 seconds. No failing fragment was removed or retried.

| Project | Python | pytest |
| --- | --- | --- |
| pvlib | 3.9.19 | 8.2.1 |
| pydicom | 3.8.19 | 4.6.11 |
| Astroid | 3.9.19 | 8.2.1 |
| PyVista | 3.9.19 | 7.3.2 |

The observer shares the test process and can be affected by its code.
These checks support diagnostics for the archived files. They cannot
certify arbitrary submissions or demonstrate defect detection. The observer
records at most 12 examples per run. Of 213 failing calls, 202 have recorded
examples. Their exception classes do not establish root causes.

Use the [original attribution and licensing notes](../../2026-12-14/testgeneval-contract-guidance/NOTICE.md)
when assessing reuse. This evidence does not grant distribution rights.
