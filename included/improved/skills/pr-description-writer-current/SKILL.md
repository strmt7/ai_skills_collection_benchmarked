---
name: pr-description-writer-current
description: Draft or revise a GitHub pull request title and body from a verified comparison. Use for branch summaries, large diffs, reviewer testing notes and updates to an existing PR.
license: MIT
metadata:
  source: Varnan-Tech/opendirectory
  source-commit: bc01f7c1c31f0af54c2924c1ec1abbb472ab1df4
  revision-status: experimental-unbenchmarked
---

# Write a pull request description

Default to a draft. Follow the repository's contribution rules. A request
for wording alone does not authorize creating, updating or publishing a PR.
Work from the supplied patch if that is all you have and state its scope.
A local draft needs no sign-in.

## Establish the comparison

For an existing PR, confirm its repository, target, head and current text.
For a new proposal, use the intended target and proposed revision. Check
that local references match the relevant remote commits before relying on
them. A default branch name or a cached tracking ref can be wrong.

Work with full commit IDs. Compare the unique merge base to the head for
the proposed changes. Read commits reachable from the head but absent from
the target for context. A symmetric history can include unrelated work from
the target. Keep staged, unstaged and untracked work separate unless the
user requested a draft about those changes.

See [comparison steps and a worked draft](references/comparison.md).
If history is incomplete or there are multiple merge bases, obtain the
authoritative comparison or explain what is missing.

## Account for the whole change

Inventory every changed path first, including deletions, renames, generated
files, dependency locks and submodule updates. Group by behavior and review
each group in bounded sections. Inspect the implementation, tests and
affected callers together. For generated changes, check the inputs and
how the result was verified. Flag omitted, binary or truncated material
that you could not assess. A diff prefix cannot establish complete coverage.

Use commit messages and issue discussion as clues to motivation. Verify
claims against the final diff. Exclude reverted work. Do not claim a speedup
from an optimization alone or infer passing tests from new test files.

## Draft and check

Follow the project template. Otherwise use a short imperative title,
then explain who is affected, what changes and why. Group supporting
details by behavior. Call out compatibility, migration, rollout or recovery
steps when applicable. Distinguish checks run on the proposed revision
from suggested checks. Include failures and skipped checks that affect
confidence. Link only verified issues and use closing language only when
closure is intended.

Keep private paths, raw logs, sensitive inputs and internal discussion
out of the body. Preserve human notes when revising a draft. Before any
authorized publication, recheck both revisions and the existing text.
Resolve intervening changes first. Report publication only after verifying
the resulting title, body and destination.
