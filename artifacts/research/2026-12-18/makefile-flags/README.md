# Verify flag changes in the C++ scaffold

A successful incremental build previously returned a stale executable after
a macro changed. It also ignored invalid compiler and linker flags on an
otherwise unchanged project. The scaffold now compares expanded commands
with the last successful command for each output. A missing dependency file
also forces that object to rebuild.

## Reproduce

On Linux with GNU Make, GCC C++ and OpenMP, run these commands from the
checkout. The [probe](probe.py) uses a temporary directory with spaces in
its name. Use only a reviewed generator and template.

```sh
dir=included/improved/skills/makefile-generator-cpp
python3 -B artifacts/research/2026-12-18/makefile-flags/probe.py "$dir"
TASK_REQUIRE_CPP=1 python3 -B -m unittest discover -s "$dir" -p test_generator.py
```

The [before and after traces](observations.json) use GNU Make 4.3 and
GCC 13.3.0 with two jobs. Each row gives the operation, Make exit code,
program exit code (null after a failed build), compile count and link count.
The executable adds the same macro value from two translation units.

| Change | Previous result | Revised result |
| --- | --- | --- |
| Macro from 2 to 6 | Program returned 4 | Program returned 12 |
| Invalid link option | Reported success | Link failed |
| Link options or libraries only | Skipped the link | One link, no compilation |
| Invalid compile option | Reported success | Compilation failed |
| Unchanged repeat | No commands | No commands |

The number of parallel compiler invocations on failure can vary. The tests
also check a partial rebuild with quoted flags, a dry run, a failed link
retry and a missing dependency file. The template uses the
[GNU Make file function](https://raw.githubusercontent.com/mirror/make/f430a65ccb5e85eb465f6a64afcbdd09f9c708ed/doc/make.texi)
to read each saved command without running a shell during discovery.

This covers a single writer with project-wide, single-line options. The same
command can still select a different compiler through the environment or read
a modified response file. Use a clean build for those changes. These component
checks do not measure model performance.
