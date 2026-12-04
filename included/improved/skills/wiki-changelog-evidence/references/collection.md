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
