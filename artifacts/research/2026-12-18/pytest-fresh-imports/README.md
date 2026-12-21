# When a passing test used yesterday's code

A source file can change without changing its size or recorded modification
time. A new Python interpreter can then accept timestamp-based bytecode for
the old source. The required-case runner now uses an empty temporary cache
during collection and execution. It restores the caller's cache setting
even when pytest raises an exception.

## Reproduce the comparison

Run the [probe](probe.py) with the runner path and the directory containing
the installed pytest 9.2.0 modules and dependencies. For example, from a
development checkout with the test dependencies installed, use the following
PowerShell commands.

~~~powershell
$modules = python -c "import pathlib, pytest; print(pathlib.Path(pytest.__file__).resolve().parent.parent)"
python -I -B artifacts/research/2026-12-18/pytest-fresh-imports/probe.py included/improved/skills/pytest-required-cases/scripts/require_cases.py $modules
~~~

Each interpreter ran eight separate cases per runner. The probe compiles
ordinary timestamp-based bytecode, then changes one digit in the product
or assertion while restoring the timestamp. It also checks the unchanged
case for each combination. Every child uses a fresh process with bytecode
writes disabled. Existing test files and caches must remain byte-identical.

| Across four Python versions | Prior runner | Revised runner |
| --- | ---: | ---: |
| Invalid cases that passed | 12 of 16 | 0 of 16 |
| Valid cases that passed | 16 of 16 | 16 of 16 |

The prior runner caught the changed assertion under pytest rewriting.
It missed the changed product under both modes. The [full matrix](matrix.json)
keeps the modes separate. These checks cover source imports during the test
run. Already loaded modules, native binaries and installed wheels require
separate identity and behavior checks. See [pytest's guidance on repeated calls](https://docs.pytest.org/en/stable/how-to/usage.html#calling-pytest-from-python-code).

## Applying these findings to parity work

A frozen reference needs a verified digest and a separate process. Give each
side equivalent private inputs. Compare typed results, error behavior,
mutations and externally visible effects. Establish which implementation
ran before attributing a result to native code. Preserve project-specific
snapshot commands only in their original context.

The archived binding guide explicitly describes retired architecture.
Its exception and argument notes can inform legacy reviews. In particular,
[callback exceptions](https://pybind11.readthedocs.io/en/stable/advanced/exceptions.html)
require attention to translation direction, and [None handling](https://pybind11.readthedocs.io/en/stable/advanced/functions.html)
depends on the parameter type. No native build was tested. Neither source
review nor these execution controls measures model performance.
