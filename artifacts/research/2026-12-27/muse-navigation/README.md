# Repairing seven issues with source lookups

**Unguided Muse solved 1/7 issues (14.29%). Guided Muse solved 0/7 (0%).**
The observed change was −14.29 percentage points. There were no
guide-only wins, one baseline-only win, six joint failures and no missing
pairs. Do not adopt this guide on these results.

All seven issues are from one project. One example changes the result
by 14.29 points. The comparison cannot establish a general effect or
the value of source lookup itself. Both conditions had the same tools.
These tasks are now development evidence and cannot enter confirmation.

[Protocol](../../../../docs/muse-navigation.md) ·
[Frozen plans](../../../../benchmarks/agent-effectiveness/development/muse-repair-v2/plans.json) ·
[Observations](observations.json) · [Summary](summary.json)

## What ran

| Measure | Without guide | With guide |
|---|---:|---:|
| Issues assigned | 7 | 7 |
| Edits accepted by the editor | 7 | 6 |
| Native resolutions | 1 | 0 |
| Previously passing tests run | 304 | 259 |
| Previously passing tests broken | 0 | 1 |
| Tests skipped | 0 | 0 |

On issue 3103, the unguided edit resolved the issue. The guided edit
specified a source block that did not occur in the visible excerpts.
The editor rejected it. It received no native verdict and counted as a
failed delivery. This explains the different regression denominators.
On issue 2665, the guided patch broke one previously passing test.
None of the six mutually submitted pairs resolved the issue in either
condition.

We froze all plans locally before inference and published the
[protocol revision](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/223203fc75c7ae79bddad8bef686e220f44cf1df)
during collection, before grading. Across seven readiness checks and
28 task requests we verified one deployment profile, distinct response
IDs, serial execution, exact messages, per-condition lookup dependencies
and no retries. No response was truncated. Sixteen requests reported
some cached tokens. The counters cannot establish cache contents or
erasure. We observed no transfer in the messages we sent.

After collection, we ran the original publisher tests for each accepted
edit in two separate checkouts. Both runs reproduced the same individual
case outcomes, patch digests and native decisions. The second run checked
the grader and environment. It supplied no additional model attempts.

## Was the relevant code visible?

A file-level hit can be misleading. The reference file appeared in all
seven edit prompts under each condition. We checked the following more
specific diagnostic **after** collection. This was exploratory and had
no role in scoring or selection.

| Source selection | Complete original regions visible out of 24 |
|---|---:|
| Lexical selection alone, computed offline | 0 |
| Unguided lookups and lexical selection | 7 |
| Guided lookups and lexical selection | 8 |

For each reference diff hunk, verify the original lines including
unchanged context against the pinned base. Count it once if the full
old line range lies inside the supplied excerpts for that path.
Use the union of visible line ranges, including adjacent windows.
A partial range earns no complete-region hit. A different valid repair
can use a different location. On 3103 the successful answer lacked
a complete reference region. Neither condition solved 3098 despite
seeing all five regions.

## What changes next

Some edits left the behavior unchanged, relied on an unverified helper
or failed to match the supplied lines. The [next experimental guide](../../../../benchmarks/agent-effectiveness/development/muse-repair-v3/coordinated-change/SKILL.md)
asks the model to trace the value before and after the edit, challenge
the change with an input that should keep working, verify the caller's
contract and select a unique block of visible lines. These are hypotheses.
The new guide has no model result. Keep it separate from the catalog
until a new comparison on different repositories justifies promotion.

[Research on reproduction tests](https://arxiv.org/abs/2607.09123)
motivates checking a failure before editing.
[Research on incomplete regression suites](https://arxiv.org/abs/2604.01518)
supports testing nearby working behaviors. Neither paper measures this
guide. We made no changes to the publisher's tests.

## Verify the arithmetic

```powershell
python tools/report_muse_navigation.py --check --json
```

This checks the frozen cohort, plan hashes, outcome groups and paired
arithmetic against the published observations. It cannot authenticate
private transcripts or replay the model. The [replay instructions](../../../../docs/muse-navigation.md#replay-privately)
cover the separate checks that require the private inputs and logs.
