# How skills and tools are improved

The redesign covers every catalog skill and maintained tool. Work remains
incomplete until each has a source-bound disposition in the
[improvement ledger](#record-individual-skill-reviews) or maintained-tool review.
Inventory, readable prose and passing packaging checks do not establish utility.
A common template pasted across the catalog is not a redesign.

Upstream mirrors remain immutable. Changes belong in attributable maintained
or repaired overlays, preserving original sources and licenses. Evidence for an
older revision never qualifies a later revision automatically.

Design and functional testing need not wait for complete model-benchmark
infrastructure. Keep new revisions experimental until their applicable evidence
supports promotion. A frozen comparison protects that comparison's inputs;
ordinary development may continue in a separately identified revision. Preserve
the earlier bytes and outcomes instead of making the entire catalog wait for
one runner or model-access dependency.

## Declare procedures for limited access

When a maintained guide has separable steps, record the minimum actions
for each in `references/actions.json`. Use the [installed
action vocabulary](installation.md#choose-a-procedure-before-acting).
Use each exact procedure ID as inline code in the body of `SKILL.md`.
For example, write “Use `trace-setting` to follow a value to its first
consumer.” The checkout and export checks require that reference.
Metadata, comments and fenced examples do not count. Explain where
each step stops and what evidence the agent can report. An inspection
may need no execution. Permission to run a test does not grant
permission to edit it.

For a technology-specific guide you can add `"$topics"` beside the
procedure names. See the [Pydantic example](../included/improved/skills/pydantic-partial-updates/references/actions.json).
Declare one to sixteen alternatives. Each is a normalized word or a group
of two to eight distinct normalized words, each 2–64 characters. Use real
product and library names. Avoid generic task words, benchmark phrases
and exception lists. For example,

```json
{
  "$topics": [["appconfigurationclient", "typescript"], ["azure", "app", "configuration", "typescript"]],
  "trace-setting": ["read-code", "read-tests"]
}
```

Ordinary lists use only action availability. A recommendation needs one
complete alternative after Unicode normalization, case folding and stop-word
removal. Group order and adjacency do not matter. Test missing words and
similar products. A group can match words in different clauses. Review the
surrounding request before acting.

Declare each new file explicitly in the package manifest before refreshing
its hashes. Verify the installed command with a relevant request, nearby
unrelated requests and incomplete permissions. Include cases where the
technology is implicit. Preserve earlier package and study identities.

## Record individual skill reviews

The [base ledger](../data/improvement_ledger.json) tracks source identities and
existing phase records. The ledger command also reads per-skill records from
`data/improvement_ledger_reviews/` and verifies the combined result. For a
custom `--ledger`, it finds review files in the sibling `<ledger-stem>_reviews`
directory.

```sh
python tools/manage_improvement_ledger.py --list-open research --limit 3 --summary
python tools/manage_improvement_ledger.py --show-skill <skill-id>
python tools/manage_improvement_ledger.py --inventory-skill <skill-id> --json
python tools/manage_improvement_ledger.py --check --json
```

### Resume a review without skipping records

Choose `research`, `revision`, or `evaluation`. Each queue puts in-progress
work first, followed by pending work. Within each group the order is category,
then skill ID. Use `--category` for an exact catalog title. The summary shows
IDs, categories, phase status and resource counts. Counts are null until an
inventory exists. Omit `--summary` to include source signatures, repository
names and mirror paths.

For the next page, pass the previous response's `next_cursor` to `--cursor`.
Keep the same phase and category. You can change the page size or switch
between summary and full records. Stop when `next_cursor` is null.

```sh
python tools/manage_improvement_ledger.py --list-open research --limit 10 --summary
python tools/manage_improvement_ledger.py --list-open research --cursor "$cursor" --limit 10
```

Set `cursor` to the returned value before the second command. A change to
any selected record can invalidate the cursor, even when the count stays
the same. Restart from the first page after edits. When working through
several batches, collect the IDs before editing or refresh the queue after
each batch. Use `--offset` only for an intentional jump on an unchanged
ledger. It cannot detect a change in ordering.

### Inspect a batch

Use `--show-skill` for one complete record. To inspect multiple skills with
one validation pass, supply their exact IDs together. The result is a JSON
object keyed by ID. An unknown or duplicate ID rejects the entire request.

```sh
python tools/manage_improvement_ledger.py --show-skills "$first_id" "$second_id"
```

With a review directory present, the inventory command records new inventories
in `<skill-id>.json`. Before writing, it checks that the normalized resource
hashes belong to the catalog's pinned tree and entrypoint. Restore a changed
mirror or synchronize the intended catalog update before retrying inventory.
Update its `phases` with reviewed resources and evidence
digests as the work progresses. Each file binds its phases to the exact source
signature and baseline phase digest. For an example, see the
[Strategic Compact record](../data/improvement_ledger_reviews/affaan-m-everything-claude-code-agents-skills-strategic-compact-skill-md.json).

Use one operation per invocation. The read-only `--gate NAME` command reads
the base ledger and prints a JSON eligibility result. It exits 0 when open or
3 while closed. Combine `--at` with `--gate` to supply an explicit UTC timestamp.

Run the ledger command without a mode after updating catalog pins. It keeps
superseded or retired reviews in the ledger's history and validates the current
reviews against their own source revisions. Active and retired skill IDs must
be disjoint. Restoring a retired skill moves its record back to active state
without silently discarding review history.

After editing declared files in a maintained overlay, refresh its package
hashes with its exact catalog ID. Repeat `--refresh-package` to include multiple
overlays in one update.

```sh
python tools/validate_improved_skills.py --refresh-package anthropics-skills-skills-mcp-builder-skill-md --json
```

The command validates the complete manifest before saving. Declare manifest
version `1` as a JSON integer and use canonical repository-relative POSIX
paths. Record package membership changes alongside the source edits.

### Preserve the original file

Record `original_raw_sha256` for the bytes at `original_path`. The catalog
digest `source_file_sha256` normalizes whitespace. Two files can share that
digest and still differ in a Markdown hard break or in the last newline.
Refresh leaves both source identities alone. Validation checks the working
copy. Inventory and export check the selected Git revision. Older manifests
without the raw digest need a reviewed migration before export.

For a new entry, compare the pinned upstream Git blob with the saved copy.
Read in binary mode. Keep [Git text conversion](https://git-scm.com/docs/gitattributes)
disabled for preserved originals. When a check fails, compare the upstream
file, the historical mirror for that revision and the saved copy before
replacing anything. Never adopt the observed digest as a repair. Retain
required source transformations and record any differences separately.
The [source comparison](../artifacts/research/2026-12-16/original-bytes/README.md)
distinguishes local integrity from upstream identity.

Before publishing a new overlay, obtain the file at the recorded upstream
commit in binary form and its Git blob ID from the source provider. Use the
file's blob ID, which differs from the commit ID. Keep the download outside
the checkout. Run this read-only comparison from the collection root.

```sh
python tools/validate_improved_skills.py --compare-original SKILL_ID UPSTREAM_FILE GIT_BLOB --json
```

The command checks the supplied bytes against the blob ID, resolves the
overlay's pinned catalog version and applies that version's normalization
policy. It accepts a regular file up to 1 MiB. A successful report identifies
either an exact byte match (`exact`) or an exact reproduction of the catalog
transformation (`catalog_transform`). Only the former establishes identical
bytes. The caller must independently verify that the blob belongs to the
recorded repository, path and commit.

A nonzero exit requires investigation. For example, a checkout can convert LF
to CRLF while preserving the normalized digest. Compare the Git bytes before
revising a saved original. Never copy a discarded example value back from an
upstream file. The [three-source replay](../artifacts/research/2026-12-18/overlay-source-comparison/comparison.json)
records the input identities and outcomes without redistributing downloads.

Refresh and export use the same [frontmatter checks](../artifacts/research/2026-12-16/skill-creator-contract/README.md).
Match the name to the overlay directory. Keep the description between 1 and
1,024 characters. Omit `compatibility` when unnecessary, otherwise supply
1–500 characters. Quoted spaces count toward these limits. Blank values
fail validation. Use strings for metadata keys and values and a space-separated
string for `allowed-tools`. Fix reported errors before retrying a refresh.
The existing manifest stays intact when validation fails.

Inspect the delivery identity of a committed overlay by its catalog ID.

```sh
python tools/validate_improved_skills.py --package-inventory anthropics-skills-skills-mcp-builder-skill-md --json
```

The inventory reads the manifest and package files from the same `HEAD` commit.
It reports the source revision and provenance path, plus each file's raw SHA-256,
Git blob and mode, and recorded normalized SHA-256.

Use `python tools/create_repaired_skill_overlays.py --check` to validate the
retained failure-derived repairs and their provenance. Regeneration reads the
recorded failures once and resolves their scenario, dataset track, and original
instructions before replacing the previous generated outputs. Cleanup verifies
the recorded ownership and directory targets before removing generated files.
Requalify a failure when its source revision is historical.
[Repair generator](../tools/create_repaired_skill_overlays.py)

## Design from the work

For each skill, establish intended users and tasks, supported versions,
prerequisites, inputs, outputs and situations where it should not activate.
Compare guidance with current primary documentation and actual development
failure modes. Review every bundled resource; a correct entrypoint cannot
qualify unreviewed scripts or references.

Build the smallest useful intervention: relevant decision rules, a reliable
workflow, examples explaining general principles and tools that remove repeated
error-prone work. Keep entrypoints compact and load detailed references when
needed. Resolve conflicts with repository instructions and installed versions.
Make missing prerequisites and uncertainty visible. Supply concrete output
verification and recovery from ordinary failures without inventing success.

For maintained tools, review public contracts and consumers, supported runtimes,
dependency graphs, determinism, resource use, failures and cleanup. Reproduce
supported installation and invocation paths. Refactor coherent responsibilities
with preserved or explicitly versioned interfaces. Measure behavior and cost
before claiming an improvement.

## Learn without fitting the test

Use development results to form a general failure hypothesis: stale API guidance,
unnecessary activation, excessive context, missing verification or incomplete
recovery. Confirm the mechanism against primary sources and independently
specified tasks beyond the revealing case. Record the hypothesis, revision and
supporting evidence before comparing the candidate.

Never add benchmark identifiers, answer fragments, reference patches,
verifier-specific exceptions or score-dependent behavior to skills or tools.
Do not search for benchmark solutions, weaken tests, omit unsuccessful attempts,
relabel exposed material as untouched, or change success criteria after seeing
results. Research methodology without importing answers into candidate guidance.
Record incidental exposure to public examples.

Audit external suite contracts and provenance before use. Popularity does not
prove oracle validity. Keep development, diagnostic and untouched evaluation
populations separate. Tasks authored from the exact skill text cannot
independently establish that skill's effectiveness.

## Decide from evidence

Qualify ordinary functionality, then compare content, natural selection, context
overhead and transfer using the [experiment protocol](agent-trial-protocol.md)
and [expanded design](benchmark-expansion.md). Match tools, budgets, models and
environments when estimating a skill effect. Separate the effect of adding a
tool from the effect of its instructions.

Promote only the revision supported by the declared evidence and population.
Record neutral, harmful, unsuitable and unavailable outcomes honestly. A skill
that helps one model can hurt another; finite experiments cannot prove benefit
for every model or agent. Publish tested scope, uncertainty, regressions, costs
and limitations. Unqualified revisions remain experimental.
