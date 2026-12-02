---
name: claude-md-generator-current
description: Create, update, or review Claude Code project instructions using the actual repository configuration and the requested scope.
---

# Maintain Claude Code project instructions

Apply the [mandatory agent tools](../../../../docs/agent-tools.md) and target
repository instructions. This guide is experimental.

Choose review, create, or update for the requested project or directory. Read
applicable instructions, including ancestor files, `.claude/rules/`, and shared
`AGENTS.md` files. Preserve relevant policy and limit edits to authorized files.

Confirm the installed Claude Code version and Project instructions setting.
With default settings, v2.1.277 and later use `AGENTS.md` as a fallback when the
working directory and its ancestors lack `CLAUDE.md`, `.claude/CLAUDE.md`, and
`CLAUDE.local.md`. Check [the documented exceptions](https://code.claude.com/docs/en/memory#agents-md).
If the shared file meets the request, reuse it. When creating a Claude-specific
file, preserve shared rules with an import relative to that file, such as
`@AGENTS.md` from the root `CLAUDE.md` or `@../AGENTS.md` from `.claude/CLAUDE.md`.
Put the actual import outside code formatting and verify its target.

Record the build, test and lint commands, prerequisites, generated-file
boundaries, and non-obvious conventions supported by source evidence. Check
manifests and workflows, run appropriate safe checks, and identify untested
commands or missing prerequisites. Add sections only when the project needs them.

Keep instructions concise. Use path-scoped rules for matching files and consult
the [memory documentation](https://code.claude.com/docs/en/memory) for import
syntax and load order. Imports expand into the same context as the parent file.

Draft with the current agent. A review reports findings and evidence. An
authorized edit updates the requested files and reports verified facts and open
checks. Follow any approval requirement that applies to the change.
