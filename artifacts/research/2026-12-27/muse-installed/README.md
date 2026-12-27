# What happened when Muse chose an installed guide?

**One repair without guides, none with the offer.** This is a replay
of four previously exposed PHP-CS-Fixer issues from SWE-bench Multilingual.
One issue changes the result by 25 percentage points. Neither the size
nor the direction of this difference can be generalized to new tasks.

[Protocol](../../../../docs/muse-installed.md) ·
[Frozen assignments](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/2ddf4cced4cbc07dafc1c7f1817e27ebbf6631bc/benchmarks/agent-effectiveness/development/muse-installed/plans.json) ·
[Observations](observations.json) · [Recomputed summary](summary.json)

| Outcome | Without skills | Two installed choices |
|---|---:|---:|
| Resolved by the publisher | 1/4 (25%) | 0/4 (0%) |
| Draft applied | 4/4 | 2/4 |
| Final edit applied | 4/4 | 1/4 |
| Truncated responses | 0/12 | 0/12 |

All four offers resulted in delivery of `tdd-workflow-current`.
Muse never selected `search-first-current`. It could inspect production
code, check exact replacements and see declaration matches. It could
reason about tests by hand. It could neither inspect existing tests nor
run the checks needed for a full test-driven cycle. This compares the
offer with no offer. It cannot isolate either guide's effect.

## Where the attempts diverged

| Issue | Without skills | With the offer |
|---|---|---|
| 7523 | The edit applied but the original failure remained. | The draft quoted text absent from the source file. The review kept it. |
| 7998 | The original failure remained. | The edit applied but the original failure remained. |
| 8064 | The repair passed the required case and all 17 preservation cases. | The draft applied. The review replaced it with an edit that quoted text absent from the source file. |
| 8075 | The required case passed but six previously passing cases failed. | Both draft and revision replaced text with itself. |

The editor requires exact lines. The retrospective check distinguishes
a mismatch against the whole file from a correct quotation outside the
visible excerpts. This extra detail never entered a model request.
Only the final answers were graded. The applicable draft on 8064 has
**unknown correctness**. Retrying, falling back or picking a patch after
grading would change the experiment.

Both sides submitted a testable edit on 7998 alone. Each preserved its
68 existing cases. Across all submissions the baseline exercised 392
preservation cases and the other side exercised 68. Reporting six versus
zero regressions without those denominators would be misleading.

## Evidence and limits

Six of ten environments remained [on hold](../muse-transfer/README.md).
The other four retained the earlier condition order. One Muse profile
served four readiness checks and 24 subject requests in sequence. Every
step had one attempt. Replaying all requests verified which messages,
source excerpts and installed guide bytes reached each condition. No
baseline request included guide instructions or the other side's answers.
The server reported cached tokens on 9 of 12 baseline and 8 of 12
collection requests. Cache counts cannot establish reuse of guide
content or rule out hidden state. Server reset remains unverified.

Both independent grading passes reproduced the controls, final edits,
publisher verdicts and individual test statuses. Grading the same bytes
twice checks reproducibility. It adds no model samples. Run
`python tools/report_muse_installed.py --check --json` to verify the
published arithmetic. Private replay also requires the approved model
records, original archives and [qualified runtime](../../../../docs/muse-transfer.md).

Keep these issues for regression checks. On fresh development tasks,
give both sides identical source access after selection and check that
the chosen procedure can actually run. Test any editor change separately.
Do not use these results to promote a guide or count confirmation tasks.
