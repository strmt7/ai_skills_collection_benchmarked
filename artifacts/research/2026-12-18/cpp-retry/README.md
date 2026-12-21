# Retrying a failed C++ build

The [results](results.json) compare the previous scaffold with the revised
[generator](../../../../included/improved/skills/makefile-generator-cpp/generate.py).
The compiler tests used GNU Make 4.3 with two jobs and GCC 13.3.0 on Linux.

1. Compile a program whose exit value comes from a header defining PRICE as 7.
2. Enable a macro that selects a compile error instead of including the header.
   Verify the compiler reports the expected error.
3. Edit the header to define PRICE as 19. Restore the original flags. Query
   Make, build the executable, run it and query Make again.
4. Separately generate a target named obj and build it.

The old compile overwrote the dependency file while keeping the old object
and its command record. The first query returned 0 and the executable still
returned 7. After the fix the query returns 1, the executable returns 19 and
the final query returns 0. The independent name check now builds successfully.

Run the [component tests](../../../../included/improved/skills/makefile-generator-cpp/test_generator.py)
with TASK_REQUIRE_CPP=1 on Linux. For a comparison with the previous template,
use its original build/obj/ prefix for intermediate files in the tests.
The revision uses build/.obj/ and keeps build/obj available for an executable.
Clean the build directory before migrating a project.

These controls cover the maintained scaffold. No model was evaluated.
