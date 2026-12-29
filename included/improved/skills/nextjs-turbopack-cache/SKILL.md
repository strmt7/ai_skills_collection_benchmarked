---
name: nextjs-turbopack-cache
description: Diagnose Next.js Turbopack build and dev cache settings, CI restore paths, Webpack selection and bundle analysis.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: 846ffb75da9a5f4e677d927af1ad4a1951652267
  revision-status: experimental-unbenchmarked
---

# Next.js bundler and cache decisions

Use this for compilation and bundle size. For stale page data, first
distinguish an old build from runtime data caching or revalidation.

## Review supplied evidence (`review-build`)

Use only the supplied text. Identify the Next.js version, build or dev
command, active bundler and effective output directory. Mark unknowns.
Compare the path the job restores with the path that command reads.

For example, with Next.js 16.5, Turbopack and `distDir: 'output'`,
restoring `.next/cache` misses `output/cache`. A development cache
cannot establish that the production build reused work. Report the
mismatch and the smallest check that would confirm it.

## Inspect the project (`trace-build`)

Read the lockfile, workspace scripts, configuration, plugins and CI
steps. Trace the working directory, flags and environment overrides
through the actual deployment command. Check development separately.
Next.js 16 defaults to Turbopack. A Webpack hook may require explicit
`--webpack` until its behavior has been ported and verified.

Report the effective settings, supporting files and any unresolved
runtime choices. Neither review authorizes commands or changes.

## With separate permission to run builds

Use a disposable workspace. Check installed CLI help and the project's
instructions before starting anything. Run the deployment build and
functional checks. Verify visible output after a source edit with the old
cache restored. A saved cache or analyzer report alone cannot prove
correctness or a speedup.

[Cache paths, safe comparison and bundle analysis](references/cache-verification.md)
