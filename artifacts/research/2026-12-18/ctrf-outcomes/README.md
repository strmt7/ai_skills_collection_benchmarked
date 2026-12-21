# How pytest-json-ctrf groups parameterized cases

With pytest 8.3.4 and pytest-json-ctrf 0.3.6, a test function passes only if every parameter passes. A failure, a setup error or a skip fixes the group outcome at the first such case. Setup errors count as failures. A later pass leaves that outcome unchanged.

| Cases per function | Pytest cases | CTRF groups | Passed | Failed | Skipped | Groups misclassified by taking the last case |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 32 | 16 | 1 | 10 | 5 | 7 |
| 3 | 192 | 64 | 1 | 42 | 21 | 35 |

The [observations](observations.json) retain the native status for every ordered combination. P means pass, F means assertion failure, S means skip and E means fixture setup error. The hashes identify the original reports. Runtime durations can change their bytes across runs.

## Reproduce the controls

Use the [recorded Python 3.12.8 image and dependency hashes](../../2026-11-25/skillsbench-v1-1-grading/observations.json) in an isolated offline environment. Place [matrix.py](matrix.py) at `/verifier/test_matrix.py`, use an empty `/work` as the working directory and provide a writable `/reports` directory. Run once with each width.

```sh
COLUMNS=240 WIDTH=2 python -B -m pytest --color=no -p no:cacheprovider -vv -rA --rootdir=/verifier --ctrf /reports/pairs.json /verifier > /reports/pairs.log
COLUMNS=240 WIDTH=3 python -B -m pytest --color=no -p no:cacheprovider -vv -rA --rootdir=/verifier --ctrf /reports/triples.json /verifier > /reports/triples.log
```

Both commands intentionally exit 1. Compare each native test name after the `test_matrix.py::test_` prefix and its status to the corresponding observation. Verify the ordered node digest before comparing grouped results. The [repository tests](../../../../tests/test_verify_skillsbench_pytest_reports.py) replay the observed mapping without the external plugin.

These are reporter controls only. No SkillsBench task or model was scored. A missing report cannot establish a zero score. An error in a complete report still needs its cause checked against the attempt and environment records.
