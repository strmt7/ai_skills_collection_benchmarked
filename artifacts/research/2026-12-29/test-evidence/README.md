# Which checks can support a result?

These are component controls on four [maintained guides](../../../../docs/installation.md#choose-a-procedure-before-acting).
They measure report handling, browser assertions and procedure selection.
No model ran. [Machine-readable observations](observations.json) include
the unsuccessful checks.

## A filtered suite can miss the same case twice

We ran a three-case pytest fixture on Windows with Python 3.14.11 and
pytest 9.2.0. The expected function adds one. Before the edit it failed
at zero. After the edit it passed at zero but returned the wrong value
for a negative input. The first two runs selected only zero and a positive
input. The observed [pytest exits](https://docs.pytest.org/en/stable/reference/exit-codes.html)
were 1 then 0. Both reports omitted the negative case.

The [comparator](../../../../included/improved/skills/verification-loop-shell-status/SKILL.md)
still confirms that zero recovered. Adding the negative case with
`--require-pass` requests review even when the remaining tests pass.
Of seven follow-up comparisons, only the complete passing suite met both
requirements. The others showed an omitted case, a failing boundary,
a skip, an expected failure, an omitted reproducer or an empty suite.
The last report was invalid. A reported pass still needs a meaningful
assertion.

## A missing score can change a comparison

With one observed gain and one incomplete pair, a tie remains possible
when the baseline passed the incomplete pair. The [paired usage example](../../../../included/improved/skills/eval-harness-integrity/references/repeated-attempts.md)
retains the graded side and bounds the change in passes across the
planned attempts. We enumerated 625 status patterns and 4,096 possible
binary completions across those patterns. Every computed range matched
the enumerated extremes. These sensitivity bounds describe only the
recorded attempts.

## Does the visible result change?

We ran the same six controlled search pages with the [earlier example](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/78575e229a9ff0f7b8058b975f9996e4615970fe/included/improved/skills/e2e-testing-current/SKILL.md)
and the [revised example](../../../../included/improved/skills/e2e-testing-current/SKILL.md).
Each page uses a local Playwright route. A second request with an
unrelated query precedes the matching response.

| Page | Previous example | Revised example |
| --- | --- | --- |
| Visible replacement | Passed | Passed |
| Expected text already present | Passed | Rejected the starting state |
| Updated text hidden | Passed | Rejected the invisible card |
| Old content retained | Rejected | Rejected the final text |
| Duplicate card | Rejected | Rejected the list contents |
| HTTP 503 | Rejected | Reported the matching status |

The starting-state check prevents a false claim of change. It cannot
establish how an application handles a later response with the same
text. Test [response ordering](../../../../included/improved/skills/e2e-testing-current/references/out-of-order-results.md)
separately. The [replay instructions](../../../../benchmarks/dependency-regressions/fixtures/playwright-current/README.md)
use the actual [Playwright assertions](https://playwright.dev/docs/test-assertions)
and no retries.

We also ran the [preview fixture](../../../../benchmarks/dependency-regressions/preview_selection_fixture.py)
by file and by test title. Each selection produced the expected events
in all ten conditions. A healthy instance allowed the write. When the
instance changed between tests the second write did not happen. These
checks cover HTTP requests. Only the search and wait controls used
headless Chromium. All owned Windows jobs closed without remaining
processes.

## Why did the compiler check change?

The first upgrade run failed. The same negative fixture still reported
TS2769 for `videosPath` and TS2353 for `snapshots`. We crossed both
compilers with both sets of Playwright and Node declarations on Windows.
All four original positive builds passed.

| TypeScript | Playwright 1.63.0 | Playwright 1.66.1 |
| --- | ---: | ---: |
| 7.0.2 | Exit 1 | Exit 1 |
| 7.1.2 | Exit 2 | Exit 2 |

TypeScript defines [distinct diagnostic statuses](https://github.com/microsoft/TypeScript/blob/715a8bf8d11b6ffac48be74167ea8caefa09e7a7/tsc/internal/execute/tsc/compile.go#L53-L59)
and [uses the compiler's emission result](https://github.com/microsoft/TypeScript/blob/715a8bf8d11b6ffac48be74167ea8caefa09e7a7/tsc/internal/execute/tsc/emit.go#L75-L79).
The table records the exits observed with `--noEmit`.
The [pinned check](../../../../benchmarks/dependency-regressions/playwright_type_controls.mjs)
now requires exit 2 and the two expected diagnostics at their exact
locations. The positive example checks status after matching the
request. The new compiler and CLI reports matched on Windows and Linux.

## Can an agent find the right procedure?

In a relocated library, each guide's access report matched its declaration
for all 512 combinations of the nine supported actions. Three of four local
routing examples moved from unavailable to a candidate. The fourth,
a request to review paired outcomes, ranked a different guide first.
The finder abstained. Select the evaluation guide explicitly when
needed. The examples describe routing behavior only. [Retrieval
research](https://arxiv.org/abs/2604.04323) and [downstream evaluations](https://arxiv.org/abs/2610.08875)
motivate testing discovery and task completion separately.
