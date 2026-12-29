---
name: makefile-generator-cpp
description: Write or repair a GNU Makefile for C++ executables. Track compiler and linker flags, header dependencies and incremental rebuilds. Use the optional scaffold for flat source layouts.
license: Apache-2.0
---

# C++ Makefile builds

Keep the project's build system, C++ driver and language standard.
Choose a procedure that fits the request and available access.

- **Draft rules** (`draft-rules`). From the prompt alone, map sources to
  objects and final outputs. Show the compile and link commands. Label
  assumptions about the directory layout, toolchain and tests as unverified.
- **Trace the build** (`trace-build`). Read the invocation, rules, sources
  and tests. Find where flags enter the graph, what each command reads
  and writes, and what the caller runs after a successful build.
- **Edit rules** (`edit-build`). Use the code and tests to change the
  affected edges and recipes. Preserve project overrides and test targets.
  Avoid unrelated migrations. Keep verification separate.
- **Verify the binary** (`verify-build`). Review code and tests before
  running authorized builds in an isolated workspace. Discover the actual
  tools and versions. Exercise the binary and inspect the rebuild decisions
  below. Stop if a required compiler or dependency is unavailable.

## Preserve the build contract

- Preserve compiler options through compilation and linking. `CXXFLAGS` can
  select language/runtime behavior that also requires link support. Keep
  `LDFLAGS` before object inputs and `LDLIBS` after them; use the C++ driver to
  link C++ objects. Respect project, environment and command-line overrides.
  For flag, configuration or mixed-language changes, check the
  [variable and configuration contracts](references/configuration-and-variables.md).
- Track included headers with compiler-generated dependency files. Build
  directories must exist before their recipes need them. Give distinct source
  files distinct object paths, including equal stems with different extensions.
- Use the project's real test command. An arbitrary executable's `--test`
  option or an echo-only target does not establish that tests ran. Add install,
  packaging or deployment targets only when the project needs and defines them.
  Qualify installation in an owned staging directory; uninstall must remove
  the installed names while preserving unrelated files.
- Before editing existing rules, inspect included Makefiles, expanded target
  names and multi-target rules. A line-based search cannot establish that a
  target is absent. Preserve the existing recipe and failure status; do not
  append generic targets with the original standard-target helper. Check the
  real command's behavior, including a failure control where practical.
- Verify a clean build, an unchanged rebuild, a changed transitive header and
  a failing compiler/linker option where those boundaries changed. Preserve
  independent work under parallel make; do not combine cleanup and a build as
  unordered parallel goals. Change a macro and verify the resulting program.
  After a failed variant, change a header used only by the last successful
  build. Restore its flags and verify that the executable reflects the edit.
  Change a link option and confirm that the executable relinks without
  recompiling objects. Test both directions and retry after a failed link.
- For generated sources, recursive sub-builds or performance changes, apply
  [build reliability](references/build-reliability.md). Verify regeneration
  and failure propagation before measuring speed; an unchanged build is not a
  clean-build comparison.

For a new, flat `src` directory of `.cpp`, `.cc` and `.cxx` files with names using
letters, digits, dots, underscores or hyphens, an optional scaffold is available:

```text
python <installed-skill-directory>/generate.py --name demo --output Makefile
```

The destination parent must exist. Generation stages the scaffold before
creating the destination exclusively. Review the Makefile before running it.
`--check` compares an unmodified scaffold without writing. The default C++20
flags are overridable. The scaffold records the linked object list under
`build/.obj`. Removing a source triggers a relink. Restoring it triggers a fresh
compile even if its timestamp predates a retained object. Check the program's
behavior after both changes and use `make -q` to verify the next build is
current. An empty source set fails the build. Never run an old binary after
a failed build.

### Verify what the compiler produced

A driver can exit successfully without creating an object. For example,
GCC accepts `-fsyntax-only` during compilation. An old object left in place
could then be linked as if it represented the new flags.

The scaffold clears staging files and the old command record, compiles
to temporary paths and checks both outputs. `-MQ` names the final object
in the dependency rule even though `-o` names a temporary file. An empty
dependency file or a rule for another object forces a rebuild. Inspect the
actual prerequisites too. A matching target alone cannot prove completeness.

Publish the command record last. A failed stage can leave files from
different attempts, so a missing record forces recompilation. The linker
also stages its output. Never use an existing binary to infer success.
Use one Make invocation per build directory. Parallel jobs within that
invocation are supported. After an interruption, rebuild before use.

Pass local static archives and additional objects as plain file paths in
`LDLIBS`, for example `make LDLIBS='lib/codec.a extra.o -lm'`. The scaffold
tracks these `.a` and `.o` files as link prerequisites. Replace a library,
check that `make -q` reports pending work with the same arguments, then
rebuild and exercise the new behavior. Unchanged sources should stay compiled.
Use explicit project rules for paths requiring shell quoting, libraries
resolved through `-l`, linker scripts and other indirect inputs. A file
replacement that preserves an old timestamp requires a forced rebuild.

The scaffold saves expanded, single-line compiler and linker commands in
`build` alongside their outputs. Use project-wide options. Do not put secrets
in command lines. Rebuild from clean when changing a tool in place, the
contents of a response file, environment settings outside the recorded
commands or the rules themselves. GNU Make 4.3 or later, a GCC-compatible C++
driver, a POSIX shell and utilities including `mv` with `-T` are required.
The latter prevents moving a staged file into a directory at the target
path. A project root containing spaces is supported. Whitespace in source
filenames, nested layouts, separate compiler outputs such as split debug
files, MSVC and shared libraries require project-specific rules.

Generation works independently of a compiler. Run package controls with
`python -B -m unittest discover -s <installed-skill-directory> -p test_generator.py`.
Build-dependent controls require GNU Make, GCC C++, ar and OpenMP on Linux; missing
tools are explicit skips unless `TASK_REQUIRE_CPP=1` requests qualification.
These component controls do not establish model improvement or full upstream
package readiness. The original security guide and other language templates
are outside this overlay's qualified scope.
