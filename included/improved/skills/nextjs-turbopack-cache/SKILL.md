---
name: nextjs-turbopack-cache
description: Choose and verify Next.js bundler, filesystem cache and bundle analysis using the installed release and workspace.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: 846ffb75da9a5f4e677d927af1ad4a1951652267
  revision-status: experimental-unbenchmarked
---

# Next.js bundler and cache decisions

Follow the project's instructions and required tools. Inspect the locked Next.js
version, package scripts, `next.config.*`, plugins, loaders and deployment.
Check the installed CLI's help before changing arguments. Next.js 16 defaults
to Turbopack with native bindings. Use `--webpack` when the installed release or
required plugins, loaders or platform need it. Check how a development launch
handles the project's `AGENTS.md` before running it.

## Filesystem cache

Check the development and build options separately. Their defaults changed in
different releases. Confirm the configured output directory and what the CI job
actually restores. Consider disabling the build cache when the environment never
restores it and the installed release supports the option.

## Verify the change

Run the project's build and functional checks. Compare equivalent workloads
with cold and restored caches and record the versions, commands, results and
untested environments. For bundle analysis, check `next analyze --help` and read
the emitted report. Run the application build separately for deployment checks.
[Cache paths, commands and build evidence](references/cache-verification.md)
