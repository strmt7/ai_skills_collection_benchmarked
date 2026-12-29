---
name: claude-md-generator-current
description: Create, update or audit repository instructions in CLAUDE.md or AGENTS.md. Verify build and test commands, nested rules, shared imports and generated-file boundaries from project evidence.
license: MIT
metadata:
  source: Varnan-Tech/opendirectory
  source-commit: bc01f7c1c31f0af54c2924c1ec1abbb472ab1df4
  revision-status: experimental-unbenchmarked
---

# Maintain repository instructions

## Review a supplied guide (`review-instructions`)

Identify the working directory, target files and intended clients.
For every instruction that could change the work, ask when it applies and
what would show it is wrong. Keep required policy separate from claims about
current behavior. From text alone, flag uncertain claims and missing scope.
A review does not authorize edits or command execution.

## Trace the instructions and commands (`trace-commands`)

Use the active agent within the authorized workspace. Check the rules on
each target path and any explicit imports. A client can load different
instructions when started at the root and in a package. Verify the actual
client version and project settings before adding another file.

For [Claude Code](https://code.claude.com/docs/en/memory), check whether
the session supports direct `AGENTS.md` loading. Under its default fallback,
a project `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` in the
working directory or above it can displace shared instructions. Check the
loaded paths with `/memory` when supported. Keep personal overrides private.
Where an explicit import is needed, use `@AGENTS.md` from root `CLAUDE.md`
or `@../AGENTS.md` from `.claude/CLAUDE.md`, outside code formatting.
Check missing targets, cycles and duplicate content.

Follow each important command from the guide through the launcher,
manifest and CI job. Record its directory, runtime, services and selected
packages. A root and a child can define the same script with different
effects. Check generated files against the generator and freshness check.
For a [workspace example](references/workspace.md), compare declarations
without running any package scripts.

## Verify command scope (`verify-commands`)

Review side effects first. Use the approved project entrypoints. Compare
the intended packages and case IDs with the actual results. An optional
script can skip a required package with a successful exit. Check lifecycle
steps and unavailable prerequisites. Verify the smallest useful test,
the broader suite and relevant build, format or type checks within scope.
Keep an unrun command labeled as such.

## Write only when asked

Keep shared rules in one place. Put exceptions where they apply and link
longer procedures. Preserve policy, developer notes and unrelated changes.
Use repository-relative paths. Exclude credentials, personal identifiers,
machine paths and transient logs. Recheck the diff, imports and examples
from each affected directory. Report the most consequential gap first,
with its location, evidence and suggested correction.
