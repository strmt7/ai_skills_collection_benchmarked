---
name: promql-validator-current
description: Validate and review PromQL expressions, recording rules and alerts. Diagnose empty results, duplicate series, many-to-many errors, wrong label sets, misleading ratios and regressions with promtool.
license: Apache-2.0
---

# Validate a Prometheus query

Start with the exact expression the engine receives. Expand dashboard
variables and time macros using representative values. Record the engine
version, evaluation time, step, lookback, metric types and intended unit.
Describe what one output series represents and what missing data should do.
If the intent is unclear, test the plausible readings before requesting a
decision. Keep production labels and raw query responses out of shared tests.

## Find the first incorrect result

1. **Parse in context.** Use the target version of `promtool check rules`
   on a rule file. For a standalone expression use a synthetic expression
   test. A dashboard range request also needs checks at multiple steps.
   Report unresolved template variables or unsupported engine extensions.
2. **Trace the inputs.** At the same timestamp, inspect each operand before
   combining them. Compare units, surviving labels, sample coverage and
   series counts against the intended population. A suffix alone cannot
   establish metric type. Check for scrape gaps, staleness and resets.
3. **Check aggregation order.** For a throughput counter, compute the rate
   per series before summing so resets stay visible. For a fleet error
   fraction, divide summed error rates by summed request rates over the
   same keys and window. Averaging per-instance fractions weights quiet and
   busy instances equally. Decide separately how to handle zero traffic
   and a missing numerator.
4. **Prove the match.** For arithmetic joins, list the match key and which
   side can repeat it. Count duplicates on the required unique side. Inspect
   missing matches in both directions. Check that copied labels preserve
   distinct output series. See the [join investigation](references/join.md).
5. **Exercise the failure.** Build a small fixture that distinguishes the
   original and proposed expressions. Assert output labels, values and
   absence at named times. For alerts, include the pending period, firing
   boundary and recovery. A comparison without `bool` filters series.
   With `bool`, false matches remain as zero-valued series and can keep
   an alert active.

Report the failing input, observed behavior, minimal correction and checks
performed. Separate confirmed defects from data assumptions and performance
hypotheses. Before recommending a faster expression, compare results across
the same time range and population, then measure query cost under comparable
conditions. A narrower selector may simply answer a different question.
