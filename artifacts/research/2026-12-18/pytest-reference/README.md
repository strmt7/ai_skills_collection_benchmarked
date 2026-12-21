# Finding common omissions in split pytest suites

A three-case fixture has one local case and two other cases. The jobs
select the local marker and its complement. The intended inventory stays
fixed while the environment changes. No test body should execute.

| Fixture | Prior reference | Revised reference |
| --- | --- | --- |
| Complete suite | 3 | 3 |
| Shared keyword filter | 2 | Rejected |
| Skipped test module | 2 | Rejected |
| Hook silently removing a case | 2 | Rejected |
| Stale timestamp-based bytecode in an imported module | 2 | 3 |
| Ignored file containing a known required case | 2 | Rejected |

Counts are the number of cases in a partition accepted as complete. Each
[Python version](matrix.json) produced the same results. The ignored-file
check supplies an independent required case to the new reference command.
Without that information, a file ignored before discovery can remain invisible.

## Repeat the comparison

Use the [probe](probe.py) with a runner path, the directory containing
pytest 9.2.0 and its dependencies, and either the earlier capture operation
or the revised reference operation. For example, from the checkout run

~~~powershell
$modules = python -c "import pathlib, pytest; print(pathlib.Path(pytest.__file__).resolve().parent.parent)"
python -I -B artifacts/research/2026-12-18/pytest-reference/probe.py included/improved/skills/pytest-split-coverage/scripts/partition.py $modules reference
~~~

Each capture runs in a separate process. The probe uses identical job
filters in both arms. A rejected reference stops that scenario before
job comparison. See the [pytest collection hooks](https://docs.pytest.org/en/stable/reference/reference.html#collection-hooks)
and [skill instructions](../../../../included/improved/skills/pytest-split-coverage/SKILL.md).
The experiment measures inventory detection. It does not measure test
outcomes, source coverage or agent effectiveness.
