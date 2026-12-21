# Collect changelog evidence

Run the collector with Python 3.11 or later and Git. It reads the local
repository and prints JSON. A run uses the resolved full commit IDs, including
when given a branch, a tag or an abbreviated commit. Start with a small limit
when surveying a long history. Make the selected Git objects available locally
before collecting history from a shallow or partial clone.

| Parameter | Effect |
| --- | --- |
| `--repo` | Read a local checkout or Git directory, defaulting to the current directory. |
| `--base` | Exclude this ancestor and its history. Omit it for recent history. |
| `--head` | Start from this commit when walking backwards. The default is `HEAD`. |
| `--limit` | Include 1 through 100 commits, with a default of 25. |
| `--repo-url` | Use a known GitHub or Azure Repos link base. The default reads the configured `origin`. |

An equal base and head produces an empty change list. A base outside the head's
ancestry produces an error. When `truncated` is true, narrow the range before
describing a release as complete. A true `shallow` field identifies a checkout
with an incomplete history. Exact full IDs let you inspect each commit with
`git show COMMIT`. Use that same commit when linking to a file version.

## Check a release range

A two-dot range follows every parent of the head and excludes the base and
its ancestors. The default limit of 25 applies to the combined history.
Inspect the merge result even if the side branch appears to describe the
whole change. Conflict resolution can alter what ships.

When the result is truncated, raise the limit up to 100. For longer histories,
split at known ancestors on the release line. For an intermediate commit
`M` with `BASE` reachable from `M` and `M` reachable from `HEAD`, collect
`BASE..M` and `M..HEAD` separately. Confirm both ranges are complete and
their full IDs do not overlap. If a single merge brings in more history than
the limit allows, report the gap. A date cutoff or the last displayed commit
can miss a different parent of the merge.

The report contains author dates, names and the original subjects in Git
topological order. Read the affected diff and documentation before describing
audience-facing changes. Use Added, Changed, Deprecated, Removed, Fixed and
Security where the project uses those headings. Group commits by intent and
cover breaking changes and migration requirements first.

GitHub HTTPS and `git@github.com` SSH origins produce HTTPS commit links.
Azure Repos `dev.azure.com` HTTPS and `git@ssh.dev.azure.com:v3` origins use
the corresponding Azure HTTPS commit path. If an origin uses another host or
an unsupported URL form, the report uses full commit IDs and leaves links empty.

[Git log reference](https://git-scm.com/docs/git-log) · [Changelog conventions](https://keepachangelog.com/en/1.1.0/)
