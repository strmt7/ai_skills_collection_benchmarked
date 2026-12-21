# Preserved skill originals

This comparison covers all 48 improvement records, including historical versions.
A matching manifest digest establishes continuity with a reviewed file. Only a
match to the pinned upstream blob establishes byte identity with that source.

Of 48 originals, 31 already matched. Restoring the line endings of
`mcp-builder-current` and `skill-authoring-current` brought the total to 33.
Their normalized catalog hashes and the instructions users receive are unchanged.
No mirrors were edited.

## Open differences

- Eight reference records differ in line endings. Their review is on hold.
- Six files match after catalog normalization. Restoring those bytes would
  introduce whitespace flagged by the repository's diff check. Resolve the
  storage and verification contract before changing them.
- `api-design-current` differs even after normalization. Reconcile its
  source revision and transformation history before attributing the difference.

## Reproduce the comparison

Use [comparison.json](comparison.json) and the manifest from this revision.
For each skill ID, resolve the path in `source_url` at the pinned commit
`tree_sha`. Check the upstream Git blob ID against `git_blob` and the raw
SHA-256 against `upstream_sha256`. Use the Git blob bytes or
`git hash-object --no-filters` on an exact copy. A checkout can change line
endings through [Git attributes](https://git-scm.com/docs/gitattributes).

Compare the SHA-256 of `original` to `preserved_sha256` and the manifest's
`original_raw_sha256`. The earlier copy is recorded in `git_sha256`.
The mirror has a separate revision and digest. Matching it alone cannot
establish an upstream match.

The tests exercise refresh, inventory and direct and library exports. These
checks measure preservation. They do not measure model performance.
