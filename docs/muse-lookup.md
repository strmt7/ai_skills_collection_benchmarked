# Does a guide help before source lookup?

This development comparison changes one thing within each pair. The
collection can add the highest-ranked eligible guide to the message
that asks Muse where to look. The default condition gets no guide,
description or catalog. Both conditions receive the same issue, source
preview and six available lookups. Each subsequent request uses only its
own condition's results and the same editing and review procedure.

The procedure is selected automatically. This tests early delivery,
including the extra context. It cannot separate the effects of timing,
wording, selection and context size by comparing with an earlier study.
It does not measure voluntary discovery by the model.

## Population and decision

Keep the [previous assignment order](../benchmarks/agent-effectiveness/development/muse-installed/plans.json)
on SWE-bench Multilingual. Four PHP-CS-Fixer issues have working
environments. Six remain on hold. These issues have already been exposed
during development. None counts toward independent confirmation.

The [frozen plans](../benchmarks/agent-effectiveness/development/muse-lookup/plans.json)
bind the issue, production tree, condition order, installed package, search
result, procedure, prompts, model options and implementation digests.
Each condition receives one navigation, one draft and one review request
per assigned issue. Alternate which condition goes first by issue. Do
not retry a generation, change the recommendation or substitute a draft
after seeing an outcome.

Use the fraction of assigned issues resolved by the publisher as the
primary outcome. A rejected edit counts as a failure. Preserve pairs
even if search returns no match. Missing records, an unqualified
environment or disagreement on replay leave the comparison incomplete.
Report gains, losses and ties. **No result on four exposed issues
establishes a transferable gain.** Keep this study separate from the
[earlier installed-guide comparison](muse-installed.md).

For diagnosis, record the number of source requests recognized and
matched, context shown, drafts and final edits that apply, editor
rejections, publisher fixes, preservation failures and truncation.
Compare preservation on the same issues graded on both sides. A
rejection executes no tests. The subset with two grades depends on
model behavior and cannot replace the primary outcome.

## What Muse receives

1. Search the complete maintained library with the unmodified issue
   and `--can read-code --can search-code --limit 1 --details`.
   No annotations, file names from reference patches, test names or
   inferred solutions are added to the query. These actions describe
   the operations still available at the navigation step.
2. On the collection side only, prepend the first returned wrapper and
   its linked instructions to the ordinary navigation request. If
   nothing matches, add nothing. Never substitute a second choice.
   This library contains 128 guides. Six declare actions. Only one
   procedure qualifies for these operations, so there is no competition
   between eligible procedures here.
3. For each condition construct the draft and review messages using
   the [same editor and feedback](muse-installed.md#what-differs-between-conditions).
   After navigation the search window has closed. No guide or earlier
   condition enters these messages. Different lookups can lead to
   different excerpts. The model may keep or replace its own draft.
   Only the final answer is submitted.

## Reproduce the comparison

For private replay use the [controller revision that reproduced both captures](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/072a25700b5e597892e9a5b6abe8a5d9fdacc202).
Later library launchers support additional options and fail the frozen
byte comparison. Keep the original search command unchanged.
Use the [qualified publisher environment](muse-transfer.md#replay-privately).
Rebuild the library from [the frozen package revision](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/e1033cb173c13692db9941604d95641edbfc49b7)
using the [maintained library instructions](installation.md).
Select all portable maintained entries. Verify the archive and extracted
files against the source revision. The controller also compares both
installed search modules byte for byte with the checkout before calling
the checkout implementation.

With a fresh private sessions directory and a fresh controls directory
under the checkout's ignored `.venv`, use
`python tools/muse_lookup.py --help`. Keep the model identifier,
environment declarations, original dataset, prompts and native
transcripts private. Supply the common options before the operation.
Use `--manifest-sha256 162f4a9eb31c26a415747fb1cc417a1892c466fd619bf6ca5d1311ea63536c20`.

- Run `freeze --task ID --runtime DECLARATION` for all four issues
  before inference. Confirm the original production tree, unchanged
  verdicts, reference repair and editor controls. A directory per issue
  stores its plan and the initial requests at positions 1 and 4.
- Follow the [paired collection rules](benchmark-subject-policy.md).
  The controller has no model transport. Use a separate readiness check
  and a fresh single-message request at each position. Run
  `advance --task ID --position N` at 2, 3, 5 and 6. Retain the JSON
  output as `NNN.receipt` alongside native responses and metadata.
- Run `audit` on all sessions before grading. Verify prefix receipts,
  message reconstruction, response and session identities, timing and
  shared profile. Compare each actual message with the ordinary controller
  applied to that condition's own answers. Cache counts cannot prove that
  the server erased prior state.
- Use `grade --task ID --runtime DECLARATION --records-sha256 DIGEST --output PATH`
  with each reviewed record digest from `issues_checked`. Repeat in a
  separate fresh output directory under `.venv`. Check the native logs,
  patch digests and case statuses independently before reporting.
