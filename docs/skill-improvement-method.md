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

Choose `research`, `revision`, or `evaluation` to see the unfinished records for
that phase. The list puts in-progress work first and sorts rows within each
status by category and skill ID. Use `--category` with the exact catalog title
and `--offset` to page through an unchanged ledger. The summary includes the
skill ID, category, phase status, and counts for inventoried and reviewed
research resources. Resource counts are null until an inventory exists. The
full page also includes source signatures, repository names and mirror paths.
Use `--show-skill` for one complete source and evidence record.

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
