---
name: makefile-validator-current
description: Validate GNU Make builds, review Makefile dependencies, diagnose stale targets and parallel build failures, and check incremental rebuilds, recipe errors and recovery.
license: Apache-2.0
---

# Verify a Makefile against its outputs

Start with the exact failing command, working directory, Make implementation,
goal and expected output. Preserve the project's variable overrides, included
files and shell. A successful default goal says little about a named target.
Distinguish a missing tool from a broken recipe.

## Read the graph before executing it

- Trace one wrong artifact back to every file its recipe reads, including
  generated headers, configuration and scripts. Check the actual target
  names after variable expansion. A source mentioned only in a recipe
  cannot trigger a rebuild.
- Mark actions phony. Keep files real. A prerequisite after `|` must exist
  but its timestamp cannot invalidate the target. Use that for directories
  that merely contain outputs. An input that changes output bytes normally
  belongs before the bar.
- Check who writes each output. Prerequisites of the same target may run
  concurrently. Listing a generator before a consumer does not order them.
  Declare the dependency on the consumer. Look for shared temporary paths
  and separate invocations writing the same file.
- Inspect includes, expansion-time shell calls and recursive Make before
  running anything. Even `make -n` can execute commands. Use an isolated,
  disposable workspace for authorized builds. Avoid dumping the full Make
  database or environment into reports.

## Test one change at a time

Build from equivalent clean inputs serially and with bounded parallelism.
Compare required output bytes or the project's semantic checks. Then repeat
without cleaning, using the same options. For a real file goal, GNU Make
`-q` returns 0 if current, 1 if rebuilding is needed and 2 on error.
A phony goal with a recipe may always require work.

Change one input and verify both the new result and an unrelated output
that should remain untouched. Establish strict timestamp ordering on
coarse filesystems. Repeat with a shared input and a deleted output.
Force a failure after writing starts and retry without cleaning. Check
whether consumers see a partial result. `.DELETE_ON_ERROR` can remove a
changed failed target but cannot restore its previous bytes.

Check the type of the output as well as its timestamp. Replace a target
file with a directory containing a marker. Try a newer directory and an
older one. Neither a freshness query nor a rebuild should treat it as a
valid file. Confirm that the marker survives and that no temporary output
lands inside the directory. Test publication separately by creating the
directory just before the final rename.

Report the smallest reproducer, the missing or incorrect edge, the repair
and the checks that ran. Keep formatter and linter results separate from
build behavior. If execution is unavailable, state which claims remain open.

Try the [two-report exercise](references/validation.md). This maintained
adaptation is unbenchmarked for agent effectiveness.
