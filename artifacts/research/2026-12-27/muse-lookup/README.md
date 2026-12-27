# Does an earlier guide improve repairs?

**Inconclusive.** Only two of four assigned pairs have complete grades.
Both versions of Muse solved issue 8064 and missed 7998. Neither
condition has a verified additional success. Do not rank the guides
or report a four-issue success rate.

| PHP-CS-Fixer issue | Without skills | With the search guide |
|---|---|---|
| 7523 | Incomplete inventory. One case missing. | Rejected. Replacement matched more than once. |
| 7998 | Rejected. Source text absent. | Failed the required fix. Preserved 68 cases. |
| 8064 | Solved. Preserved 17 cases. | Solved. Preserved 17 cases. |
| 8075 | Failed the required fix and six preservation cases. | Incomplete log. The publisher could not decode it. |

Only 8064 received complete native grades on **both** edits. The
other fully scored pair includes a rejection. Totals for regressions
across different issues would be misleading. The summary gives a
conservative range of −50 to +50 percentage points when both incomplete
pairs are left entirely open. Retaining the known failures in those
pairs narrows the possible difference to −25 to +25 points. These are
bounds on four assignments, not confidence intervals.

## What changed before editing?

| Across four issues | Without skills | With the guide |
|---|---:|---:|
| Source requests | 19 | 24 |
| Recognized by the lookup tool | 16 | 21 |
| Matched source | 11 | 15 |
| Drafts that applied | 2 | 3 |
| Final edits that applied | 3 | 3 |
| Truncated responses | 0 | 0 |

All four navigation replies and subsequent draft requests differed.
The guided condition used every available lookup. An additional
matched query can lead to redundant material. Neither the number of
matches nor the number of valid edits demonstrates a better repair.

As an exploratory variability check, compare only the unassisted
conditions across this and the earlier installed study. All four
initial request bodies matched byte for byte. Three draft request
bodies also matched. **None of those three identical inputs yielded
identical draft text.** Use the two private sessions and compare each
default request file and corresponding message content at the same
stage. Do not attribute every observed difference to instruction text.

## What happened to the incomplete grades?

On 7523, the unassisted patch referenced an undefined constant.
PHPUnit reported 237 errors in 237 tests. The publisher parsed 236
named failures and returned an unsuccessful verdict. One preservation
case was missing from the parsed inventory. We retained the verdict
as a diagnostic and withheld the grade under the original completeness
rule. The guided edit failed the editor check.

On 8075, the guided patch produced 54 PHPUnit failures out of 72
tests. Four lines of failure output included bytes that could not be
decoded as UTF-8. Both attempts stopped during parsing, before the
controller reached the unassisted patch. We executed the missing
unassisted submission separately in each grading directory, using
the same frozen inputs and publisher runner. Its complete result
agreed on both runs. No generation was retried. We retained the
original logs without replacement characters or invented case labels.

A future runner should grade each condition independently and preserve
the exact bytes even when reporting fails. Qualify how the upstream
parser handles non-text diagnostics and incomplete case lists before
starting a new study. Keep this study as recorded.

## What changed in this test?

We gave Muse one installed procedure **before** its only chance to
ask for source files. The [package](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/e1033cb173c13692db9941604d95641edbfc49b7) contained 128 maintained choices.
We queried it using each unmodified issue description, allowing reading
and searching code. The only eligible procedure was
`search-first-current`. We delivered the wrapper and instructions
in the first guided request. Neither later request contained the guide.
The comparison measures automatic delivery. It does not measure voluntary
selection or the ability to choose between several usable procedures.

The [routing check](routing.md) found that the same setup would also
suggest this procedure on 60 standalone math problems. No study
messages were changed based on that check. Before automatic delivery,
verify that the task needs the offered operation.

## What the evidence covers

- [Protocol](../../../../docs/muse-lookup.md) and [frozen plans](../../../../benchmarks/agent-effectiveness/development/muse-lookup/plans.json).
  The four issues previously appeared in the [installed study](../muse-installed/README.md).
  Six environments remained on hold before inference. No new issue counts
  toward confirmation. Comparing the studies cannot isolate the effect of
  changing when guidance arrives.
- Twenty-four one-message requests, plus four readiness checks. One
  profile revision, distinct response IDs and alternating condition order.
  We reconstructed each request from only that condition's replies and
  checked that the procedure appeared exactly where intended. Server
  cache erasure could not be verified.
- [Observations](observations.json) and [summary](summary.json).
  A rejected edit gets no test run and remains a failure. We ran the publisher tests for
  each applicable edit twice on separate checkouts. Both runs
  used the same captured bytes. Repeating the grader does not constitute
  another model trial.
- Neither condition received project test feedback. A [separate
  diagnostic](../ordinary-tests/README.md) used the **earlier** edits.
  Those controls do not score this study.

## Verify the results

Check the public score using Python from the repository root.

```sh
python tools/report_muse_lookup.py --check --json
```

The public check verifies the frozen population, routing record,
editor outcomes, publisher counts and calculations. It cannot
authenticate private replies. For private replay supply the captured
sessions, the original control outputs, both grading directories, the
frozen archive and its installation, the model identifier file and the
pinned dataset. This step uses the original study environment.

```powershell
python tools/report_muse_lookup.py --check --json `
  --sessions $sessions --controls $controls --grades $grades --repeat $repeat `
  --package $archive --installed $installed --model-file $modelFile --parquet $dataset
```

Check that `private_replay` is true. Replay recomputes the actual
requests, submitted patches and native verdicts from retained evidence.
It starts no models or containers.

For an exact execution replay, the frozen `grade` command stops on
the first incomplete parser result. Expect nonzero exits for 7523
and 8075. Keep each output directory. For 8075 only, verify the
original controls and first log, then reconstruct the default
submission with `checks.replay`, `check_delivery` and
`trial.task.submission` from the [controller](../../../../tools/muse_lookup.py).
Require a previously absent default directory. Invoke
`muse_repair.trial` with that directory's fresh client, the same
runtime and task specification, the reconstructed edit and its
visible excerpts. Do not create a replacement aggregate result.
Private replay checks both sets of execution receipts, including
the partial logs and the independently executed submission.
