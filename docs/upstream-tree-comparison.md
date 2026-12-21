# Reviewing an upstream source update

Before replacing a source lock, compare the selected skills against the new
upstream commit. This preserves a per-skill list of changed Git resources and
identifies missing entrypoints; it does not decide whether to admit an update.

Use the repository name **and the locked commit** to identify a package group.
The same repository can supply retained and current groups. The inspector
checks a retained tag at its original version. A missing latest release can
select the default branch only for a branch-based lock. Investigate moved
tags, unresolved release pins and duplicate repository/commit pairs before
comparing trees. The snapshot digest covers the exact lock bytes, including
line endings.

The [Everything Claude Code comparison](../artifacts/research/2026-10-28/ecc-upstream-tree-delta.json)
covers all 30 skills selected from the pinned `v1.10.0` source and compares them
with `v2.2.3`. All 30 source directories differ, and two selected entrypoints
are absent at their old paths. Each record includes the old and new Git object
IDs and modes for every changed resource. The improvement ledger links this
inventory to each affected skill; individual research remains in progress.

The [scientific skills comparison](../artifacts/research/2026-10-28/scientific-upstream-relocation-delta.json)
examines all 134 locked selections against the `v2.72.0` release using the
explicit `scientific-skills` to `skills` directory mapping. It finds 129
candidate entrypoints and five missing paths; all 134 mapped resource sets
differ. These are raw source differences, not validated skill replacements.

## Comparing a move across several folders

Run the comparison once with the recorded paths. Then repeat with
`--match-moves` and a separate output file. Use this option when upstream
splits a collection across categories. Keep `--relocate` for one known prefix
change. The two options are mutually exclusive.

The second report preserves each locked ID and source path. It proposes a
`target_source_path` only when a folder disappears and a new folder has the
same exact name. The name must identify just one `SKILL.md` in each complete
tree, including unselected packages. Both entrypoints must be regular files.
An ambiguous name, a surviving folder or a root skill stays at its recorded
path. Check the original report for removals and the second for changes to
the proposed packages, including scripts, references and file modes.

A tree request by commit may return the requested commit ID in `sha`. In
that case the verifier still reconstructs every tree and checks the root
against the paired commit's tree ID. A different commit ID is rejected.

### BrowserAct example

The [December review](../artifacts/research/2026-12-15/browseract-source-review/review.json)
compares all 32 locked selections at
[`749ed521`](https://github.com/browser-act/skills/tree/749ed52133b85606cf402b7fda95949542cbb8f8)
with [`593316aa`](https://github.com/browser-act/skills/tree/593316aa0f8ccd88bdf745c92b24a50641701973).
At the recorded paths 31 entrypoints disappeared. Across five destination
groups, 30 candidates have identical resource inventories. The WeChat
instructions and script both changed. The core skill stayed in place but
removed its local notes and now requests workflow content from a separate
CLI. The 71 additional entrypoints fall outside this comparison.

Keep the current pin while reviewing the CLI dependency and testing WeChat
input and failure handling. A direct rebuild would derive new IDs from moved
paths and discover additional packages. Before adoption, select the reviewed
paths explicitly, preserve old IDs and installation names, and verify historical
evidence and exported resources independently. See the [usage limits](skill-limitations.md).

## Reproduce a comparison

The recorded comparison includes its exact verifier, GitHub API responses, and source lock
under [source snapshots](../artifacts/research/2026-10-28/ecc-source-snapshots/).
The larger responses are compressed without changing their decompressed bytes.
To verify the recorded result without network access, run:

```powershell
python artifacts/research/2026-10-28/ecc-source-snapshots/generator.py.txt --repo affaan-m/everything-claude-code `
  --lock artifacts/research/2026-10-28/ecc-source-snapshots/source-lock.json.gz `
  --old-commit artifacts/research/2026-10-28/ecc-source-snapshots/old-commit.json `
  --old-tree artifacts/research/2026-10-28/ecc-source-snapshots/old-tree.json.gz `
  --new-commit artifacts/research/2026-10-28/ecc-source-snapshots/new-commit.json `
  --new-tree artifacts/research/2026-10-28/ecc-source-snapshots/new-tree.json.gz `
  --output artifacts/research/2026-10-28/ecc-upstream-tree-delta.json --check
```

In other shells, use their line-continuation syntax or put the arguments on one line.

When an upstream project moves all selected skills under a different directory,
pass `--relocate OLD_PREFIX NEW_PREFIX` to compare corresponding relative paths.
Both prefixes must be existing, distinct Git trees and the old prefix must cover
every locked entrypoint. The report records the proposed target paths. Matching
paths are candidates for review, not proof that the skills are equivalent. The
changed-skill count reflects resource differences after mapping; moving an
otherwise identical tree does not by itself count as a content change.

For a new comparison, use `tools/compare_upstream_trees.py` and capture GitHub
Git Data API responses for the two exact
commits and their root trees. Tree requests must use `?recursive=1`, and the
returned `truncated` value must be false. Do not substitute web-page text for
API responses. The old commit must match the selected source lock. The tool
reconstructs every Git tree object against the root identified by each commit
response. It records hashes of the decompressed input bytes and the tool.
`--check` requires those exact inputs and verifier bytes; the retained verifier
keeps the historical result reproducible if the active tool changes. A fresh API
capture can have a different response hash even if the Git trees are equal.
To bind a stable release to the candidate commit, provide both `--release` and
`--tag` with the captured API responses. This check supports tags that directly
reference a commit; annotated tags require a separately verified resolution.

Commit-to-tree bindings depend on the authenticity of the supplied API
responses; signatures are not verified. The tool supports SHA-1 Git object IDs,
whose matching hashes do not rule out collisions. A directory can include nested skills,
symlinks, or submodules, so this raw comparison is not the catalog's mirror
admission, a content or license review, a runtime test, or an agent benchmark.
Resolve missing paths and validate the entire selected source before updating
the lock. Preserve old source evidence and frozen benchmark inputs.
