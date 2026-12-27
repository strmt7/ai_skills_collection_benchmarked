---
name: review-local-branches
description: Use only on explicit request to review or clean up local Git branches and linked worktrees. Distinguish integrated history from matching patches and preserve work that exists only locally.
license: CC-BY-SA-4.0
metadata:
  invocation: explicit
  revision-status: experimental-unbenchmarked
---

# Review local branches and worktrees

An inventory request stops at the report. Keep remote branches, tracking
refs and repository configuration unchanged. Respect the project's
protected branches and publication rules.

## Establish the target

Identify the integration ref from the request or the project's policy.
Use a full ref name. An upstream can track a contributor's own topic
branch. Even a successful `git branch -d` check against that upstream
would say nothing about integration into the project's default branch.

Read the local snapshot with separate Git invocations. Pass every ref
or path as one argument. Do not build shell commands from the output.

```text
git for-each-ref --format=%(refname)%00%(objectname)%00%(upstream) refs/heads/
git worktree list --porcelain -z
git rev-parse --is-shallow-repository
```

These are argument lists. Quote the entire format argument in a shell.
Split the first output into lines, then each line on NUL. Empty upstream
fields are meaningful. Parse the worktree output as NUL-delimited fields
with an empty field between records. Preserve paths exactly.

A remote-tracking ref reflects a previous observation. Record any limits
on freshness. Neither a missing upstream nor a matching name, prefix,
date or pull request proves that a branch can be removed.

## Decide separately for each tip

1. Preserve the target, protected branches and any branch checked out in
   any worktree. Record detached worktrees separately. Hold missing,
   inaccessible, locked or prunable worktrees for review.
2. Resolve the target and candidate with
   `git rev-parse --verify --end-of-options <full-ref>^{commit}`.
   Pass the ref and suffix together. Record both full object IDs.
3. Run `git merge-base --is-ancestor <candidate-id> <target-id>`.
   Exit 0 means the target contains that history. Exit 1 means ancestry
   was not found. Other exits are errors. Hold incomplete history,
   unresolved refs and failed checks. An integrated tip can still name
   a branch someone needs.
4. For a suspected squash or rebase, inspect the merged change and any
   later local commits. A squash can contain yesterday's implementation
   while the local branch also contains today's fix. Keep the branch if
   ancestry is unproven, even if a diff is empty. Report evidence of
   equivalent content separately.
5. For each linked worktree considered for removal, run

   ```text
   git --no-optional-locks -C <path> status --porcelain=v1 -z --untracked-files=all --ignored=matching --ignore-submodules=none
   ```

   Treat an error, any output, a nested repository, submodules, an
   operation in progress or uncertain ownership as a reason to keep it.
   An ignored local file can be the only copy. A clean detached worktree
   can contain unique commits. Establish a durable independent ref for
   that history before considering removal. Leave the primary worktree
   in place.

## Act only on the approved selection

Report each candidate, target, recorded tips, worktree state, evidence
and disposition. For cleanup, let the user select the exact items and
confirm the proposed commands. Exclude active work and any uncertain
item. Keep a recoverable record of the tips outside the proposed removal.

Recheck refs, checkouts, ownership and local changes immediately before
each operation. Stop if anything changed or another writer could race.
Remove only an approved clean linked worktree with
`git worktree remove -- <path>`. Re-inventory before considering its
branch. For an approved integrated branch use
`git branch --delete -- <local-name>`, stripping only the exact
`refs/heads/` prefix. A refusal is a reason to investigate. Never
escalate to force, bulk deletion, pruning or filesystem removal.

Verify the remaining refs and worktrees. Report successes, refusals
and skipped items individually. Keep local paths and filenames private.
