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

Use the current agent. Keep repository analysis in the authorized workspace.
A review produces findings. For an edit, change only the requested files.
Preserve existing policy, developer notes and unrelated local work.

## Decide where each rule belongs

Identify the working directory, files being changed and intended clients.
Read the applicable repository instructions from the root to each target.
Check nested guides, path-scoped rules and explicit imports. Distinguish
a rule that applies everywhere from a package-specific exception.

For Claude Code, check the installed version, project settings and
[documented loading rules](https://code.claude.com/docs/en/memory).
Look for `CLAUDE.md`, `.claude/CLAUDE.md`, relevant `.claude/rules/` and
shared `AGENTS.md` files. Verify what the client loads before adding a
new guide that could displace a shared fallback. Keep personal overrides
private. Do not copy home-directory instructions into a repository.

If the shared guide already works, reuse it. Where Claude needs an import,
resolve it relative to the importing file. For a root `AGENTS.md`, the
import is `@AGENTS.md` from root `CLAUDE.md` or `@../AGENTS.md` from
`.claude/CLAUDE.md`. Place it outside code formatting. Check for cycles,
duplicate content and missing targets. Imported text also uses context.
Use ordinary links for optional detail.

## Verify the work a contributor needs to do

1. Trace setup and validation from the project's entrypoints, lockfiles
   and CI jobs. Record the working directory, required runtime and any
   service prerequisites. Prefer the project's supported launcher.
2. Check the smallest useful test, the broader test suite and relevant
   build, format or type checks. Distinguish a declared command from a
   successful run. Inspect side effects before running anything. Record
   an unavailable prerequisite explicitly.
3. Identify generated files, their editable sources and regeneration
   commands. Verify the relationship against a generator or freshness
   check. Explain non-obvious boundaries using stable paths and symbols.
4. Resolve disagreements between docs and observed behavior. Keep the
   evidence and uncertainty in the review. Do not invent a policy to
   fill an empty section.

For a worked example and an optional package script check, see
[reviewing a workspace guide](references/workspace.md).

## Keep the result useful

Retain information that changes a decision or prevents a recurring mistake.
Put shared rules in one place. Link to longer procedures. Remove duplicate
setup steps and generic framework advice. Use repository-relative paths.
Keep credentials, personal identifiers, machine paths and transient test
logs out of the draft.

Check the final diff from each affected directory. Verify links, imports
and command scope. Report what changed, what was tested and what remains
unverified. For an audit, rank findings by their effect on actual work and
cite the location, evidence and suggested correction.
