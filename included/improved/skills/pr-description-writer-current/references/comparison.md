# Verify scope before writing

From the target checkout, use the packaged [scope helper](../scripts/scope.py)
with Python 3.11 or later and Git. Supply the path to the script followed
by the full target and proposed commit IDs. The helper uses the current
working directory. It does not fetch, change branches or contact GitHub.

```text
python PATH_TO_SCOPE_SCRIPT BASE_COMMIT HEAD_COMMIT
```

Check the returned IDs against the intended comparison. A move counts as
a deletion and an addition in this inventory. That makes the count independent
of a similarity threshold. A changed submodule counts as a path. Inspect
its revision separately. Counts describe scope only.

For a closer look, substitute the verified IDs in these read-only commands.
Replace GROUP_PATH with one literal path or directory from the inventory.
Repeat for all groups. Review the output privately.

```text
git log --oneline BASE_COMMIT..HEAD_COMMIT --
git diff --no-ext-diff --no-textconv --name-status --find-renames MERGE_BASE HEAD_COMMIT --
git --literal-pathspecs diff --no-ext-diff --no-textconv MERGE_BASE HEAD_COMMIT -- GROUP_PATH
```

## Fictional example

The target gained a new dashboard after the feature branch diverged.
The proposal changes an export formatter and adds a regression test.
An earlier formatting experiment was reverted. The author reports one
focused test passing at the proposed revision. No full-suite result is
available.

### Preserve leading zeroes in exported account codes

The CSV exporter now writes account codes as stored. Converting the codes
to integers dropped leading zeroes and prevented matching the exported
rows to the original records.

**Verification**

The focused exporter test passed. The full suite has no recorded result.

**Suggested reviewer check**

Export a row with code `0017` and inspect the raw CSV. Expect `0017`
in the account code field. A spreadsheet can apply its own numeric
conversion when opening the file.
