# Check a Python call example

Use Python 3.11 or later with grammar support for the target file. From
the installed skill directory, substitute one explicit module path.

```text
python -I -B scripts/declarations.py MODULE.py
```

The helper checks whether the module compiles on the selected interpreter
without running its code. Fix syntax errors and syntax warnings first.
Compilation cannot confirm imports, runtime behavior or public visibility.

The helper lists direct module functions in order. It retains duplicate
definitions and flags decorators. It omits type annotations and replaces
each default with an ellipsis. It includes private definitions. Confirm
public exports, runtime wrappers and actual defaults separately. Empty
output under `declarations` means no direct function definitions were found.
Methods, conditional definitions, aliases and re-exports are outside scope.
Exit 2 means the file could not be inspected, including files over 1 MiB.
Keep the inventory private.

## Worked example

Suppose a package publicly exports the following function.

```python
def label(value, /, *, prefix="item"):
    return f"{prefix}-{value}"
```

The parameter field is `value, /, *, prefix=...`. The slash requires
`value` by position. The star requires `prefix` by name. Read the default
from the definition before writing the example. Test the public import
in the installed package before claiming it works.

```python
assert label(7) == "item-7"
assert label(7, prefix="box") == "box-7"
```

The call `label(value=7)` raises `TypeError`. A document that shows it as
a valid invocation would mislead readers even if the argument names match.
