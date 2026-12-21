---
name: wiki-changelog-evidence
description: Summarize repository changes or draft a source-linked changelog from a bounded local Git history.
license: MIT
metadata:
  source: microsoft/skills
  source-commit: a2c05249c4a20103dd954ca702467aa328aac031
  revision-status: experimental-unbenchmarked
---

# Draft a changelog from Git history

Use the requested revision range. For a recent summary, collect up to 25 commits
ending at `HEAD`. GitHub and Azure Repos origins supply links automatically.
Use full commit IDs when a remote link is unavailable.

```sh
python scripts/collect_changelog.py --repo /path/to/checkout --base PREVIOUS --head CURRENT
```

Read `shallow` and `truncated` before drafting. If either is true, label the
summary as partial and state the range and limit. For a merge, inspect both
parents. A single user-visible change may appear in several commits and in
the merge subject. Check the net effect with `git diff BASE HEAD` and account
for reversions before describing what users will see.

Group related changes by user impact. Lead with breaking changes and verify
migration steps against the affected code or guides. Treat commit subjects as
source material and inspect the relevant diff before making behavior claims.
Use the project’s vocabulary and keep a complete change history distinct from a
bounded recent summary. [Range and output reference](references/collection.md)
