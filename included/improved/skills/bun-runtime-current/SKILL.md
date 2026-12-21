---
name: bun-runtime-current
description: Use when maintaining a Bun project, evaluating a Node-to-Bun migration, or diagnosing Bun package, test, runtime, or bundler behavior.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Work with Bun reliably

Read the project's commands, package manager declaration, lockfiles,
`bunfig.toml`, CI and deployment settings. Identify which roles Bun serves
today. Installing dependencies, running source, executing tests and targeting a
bundle are separate choices. Change only the roles the task requires.

## Reproduce installation

Use the project's admitted Bun version and the appropriate publisher build for
the host CPU. Find the project or workspace root that owns the dependency graph.
For a reproducible Bun install, require the project's committed, compatible Bun
lock file before invoking `bun install --frozen-lockfile`. Confirm the lock
remains unchanged and that the intended dependency resolves from a clean
checkout. On Bun 1.4.5, a frozen install without any lockfile can succeed and
leave the project unlocked. [Bun lockfiles](https://bun.com/docs/pm/lockfile)

For a package-manager migration, compare the previous and proposed graphs.
Check workspace links, peer resolution, lifecycle scripts and native add-ons
that the project uses. Update the lock, install commands and CI as one verified
change.

## Check behavior at each changed boundary

Run the project's test command with its declared Bun version. Record the
effective filters and shards. Reconcile required cases by file, suite and
title, using source locations to distinguish duplicates. Check skips and
todos. A focused run covers only its selection.

Inspect [expected failures](https://bun.com/docs/test/writing-tests) before
counting passes. On Bun 1.4.5, a broken assertion inside `test.failing` can
produce exit 0 and a [JUnit](https://bun.com/docs/test/reporters) case with
one assertion and no failure. For a required behavior, run an ordinary
assertion in an isolated control. Confirm the defect fails for the intended
reason and the fixed implementation passes. Preserve the original suite
and report expected failures separately.

Run the project's type checker separately. Bun can execute transpiled
TypeScript with invalid static types. Use the project's environment file
or syntax appropriate to its shell.

Exercise the actual application entrypoint and the Node APIs, module formats
and native dependencies it uses. Use a Bun-specific API only when the declared
runtime and consumers support it. Choose the bundle target explicitly, and
execute the result with that target runtime. Check deployment settings against
the platform's current documentation and verify the deployed entrypoint.
[Bun runtime](https://bun.com/docs/runtime)
