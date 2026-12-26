---
name: github-readonly
description: Inspect GitHub repositories, pull requests, issues and releases using an authorized connector or GitHub CLI. Use for exact object lookups, complete paginated listings and pinned source comparisons. Excludes publishing and account setup.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  revision-status: experimental-unbenchmarked
---

# Read GitHub data

Identify the host, owner, repository and requested scope. Distinguish a
single object, a filtered list and a historical snapshot. Respect the
workspace's access rules. Use the approved connector when available. If a
read is missing and local CLI access is allowed, use an already authorized
`gh` installation. Do not change accounts or permissions to resolve a failed read.

## Choose the smallest sufficient read

- **One object.** Select fields explicitly. For example, replace the repository
  and number in `gh pr view 123 --repo github.com/OWNER/REPO --json number,state,headRefOid`.
  Verify the returned number and revision before interpreting another result.
- **Source at a revision.** Prefer an existing checkout when it contains the
  commit. Resolve the requested ref once. Read the file at that commit, even
  if the working tree has edits. For a remote comparison, request the exact
  tree and blob through the approved provider. A truncated tree cannot
  establish absence. Avoid downloading an entire repository for one file.
- **All matching objects.** Establish the state filter, ordering and stopping
  rule. Follow pagination to exhaustion or disclose the requested limit.
  Distinguish a release from a tag and a pull request from an issue.

## Example: list pull request numbers across all states

Replace `OWNER/REPO` and select the intended host. This command requests
one number per line, oldest first. It uses no external JSON processor.

```sh
gh api --hostname github.com -X GET repos/OWNER/REPO/pulls -f state=all -f sort=created -f direction=asc -f per_page=100 --paginate --jq '.[].number'
```

Keep `-X GET`. Adding fields otherwise changes the CLI's default method to
POST. The endpoint defaults to open pull requests and 30 results per page.
Increasing page size alone does not request the next page. For page-shaped
JSON, replace `--jq '.[].number'` with `--slurp`. The latter returns an outer
array of pages. Count records inside the pages, not pages themselves.

Check the final command status before using any output. An error on a later
page can leave earlier rows on stdout. Treat them as incomplete and keep
them out of totals. An access error is not an empty list. If the set changes
while paging, check for duplicate IDs and reconcile against a stable cutoff
or repeat the read. Equal counts alone do not prove equal membership.

Report scope, filters, revision or observation time, completeness and
remaining uncertainty. Return only the fields needed for the task.

[CLI request options](https://cli.github.com/manual/gh_api) ·
[Pull request filters](https://docs.github.com/en/rest/pulls/pulls?apiVersion=2026-03-10#list-pull-requests)
