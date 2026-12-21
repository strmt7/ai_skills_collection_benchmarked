---
name: explain-pull-request
description: Explain a GitHub pull request from its changed files, commits and tests. Check revision drift, missing pages and incomplete patches before summarizing behavior or drafting a review comment.
license: MIT
metadata:
  source: Varnan-Tech/opendirectory
  source-commit: bc01f7c1c31f0af54c2924c1ec1abbb472ab1df4
  revision-status: experimental-unbenchmarked
---

# Explain a pull request

## Establish what changed

Resolve the repository and PR number using the available integration. If
“current” maps to several requests, clarify the target. Record the base
and head commits, state, draft status and changed-file count. Treat the
description and commit messages as the author's account of intent.

Read all file pages, even if a page contains no text patches. Keep exact
paths and both names for renames. Compare distinct paths with the reported
count. Recheck both revisions and totals after retrieval. If they moved,
restart the comparison or explicitly date the earlier snapshot. Check
whether the state, title or description also changed before quoting them.

For GitHub REST captures, the optional [inventory checker](examples/pr_inventory.py)
takes two decoded PR objects bracketing the file pages. Call
`inspect_changes(before, pages, after)` where each page is an array of file
objects. It checks counts and unified diff hunk lengths locally. A repeated
path or changing snapshot requires fresh evidence. Matching counts cannot
detect an equal-size substitution or prove that anyone read a file.

## Inspect the material changes

Group files by behavior. Trace at least one affected input from a caller
through the changed code to an observable result. Inspect tests, migrations,
configuration, generated output and removed paths where they affect the
answer. Record which groups you actually inspected. A large diff deserves
a shorter explanation, not a shorter evidence window.

- For local Git evidence, compare the pinned head to the PR's merge base.
  Comparing the two branch tips directly can include unrelated base changes.
  Reconcile differences in rename detection and file inventory.
- For an absent or inconsistent patch inspect the exact old and new objects
  where available. Check mode changes, renames, deleted files and binary
  assets explicitly. A missing patch does not imply a binary file.
- Distinguish tests added from tests observed passing at the relevant head.
  If behavior is unclear, name the concrete check that would resolve it.

## Write for the reviewer

Lead with who sees a difference and under what condition. Anchor it to
one or two changed symbols or paths. Separate the author's reason from
the observed behavior. Keep the summary short. Include material unknowns
even when the user asks for brevity.

For example, “The importer now skips empty rows before validating dates.
The new test covers a blank final row. I could not inspect the updated
workbook, so its example data remains unverified.”

Default to a draft. Post only with explicit authorization for the target PR.
Recheck its head and existing comments first. If posting times out, reconcile
the comment history before retrying. Return the confirmed comment link.
