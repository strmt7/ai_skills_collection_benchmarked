# Incremental C++ builds after a source disappears

The previous scaffold could report success and run the previous program after
a source disappeared. The new template compares the sorted object list with
the one saved after a successful link. A removal forces a link. A newly listed
source also forces compilation even if a retained object has a newer timestamp.

## Reproduce

On Linux with GNU Make, GCC C++ and OpenMP, run from the collection root.

```sh
dir=included/improved/skills/makefile-generator-cpp
TASK_REQUIRE_CPP=1 python3 -B -m unittest discover -s "$dir" -p test_generator.py
```

The membership test links a program whose return value comes from a second
translation unit. Removing that file should change the value from 7 to 0.
Restoring a different implementation with an old timestamp should change it
to 11. The test also checks an intentional link failure and retry, an unchanged
object, an up-to-date build and cleanup with an empty source directory.

[Separate before and after runs](observations.json) used GNU Make 4.3 with
two jobs and GCC 13.3.0 in a temporary project with spaces in its path. Each
row gives the operation, Make exit code, program exit code (null if the build
failed), compilation count and link count. The previous binary returned 7
throughout. The revised build linked once without compiling on removal and
compiled one file on restoration. Both unchanged builds did no work.

This checks membership changes across completed builds. It assumes a single
build owns the output directory. Changing flags, replacing a file in place
without advancing its timestamp or modifying sources during a build requires
separate handling. These are component checks. No model attempts were scored.
