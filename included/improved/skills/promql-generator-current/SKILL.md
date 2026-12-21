---
name: promql-generator-current
description: Write or repair PromQL queries, Prometheus recording rules and alerts for dashboards, service error ratios, latency, throughput and resource saturation. Verify label matching, counter resets, missing data and alert timing with promtool.
license: Apache-2.0
---

# Build a Prometheus query

State the question in operational terms. Identify the measured event,
unit, population, evaluation time, desired output labels and action a
reader will take. Check the target engine and version, scrape and rule
intervals, metric metadata and representative series. If these are
unavailable, label assumptions and provide a validation query. Keep
private labels and production samples out of shared examples.

## Preserve the measurement

- Start with a bounded selector. Check cardinality and labels before
  joining. Include cluster or tenant boundaries when the same job name
  can occur in multiple populations. Verify that every intended many-to-one
  join has one row on the lookup side for each matching key.
- For counters, compute the rate per series before aggregating. A reset on
  one replica can disappear in a sum. Use a range with enough observations
  for the actual scrape cadence and expected gaps. Distinguish events per
  second from estimated events over a window. For gauges choose the current
  value or an explicit time aggregation.
- For a population ratio, aggregate numerator and denominator separately
  to matching dimensions before dividing. Preserve the difference between
  no matching events, zero traffic and absent telemetry. Decide how each
  should appear. A global zero fallback can create an unrelated unlabeled
  series. Confirm completeness before interpreting missing errors as zero.
- For classic histogram quantiles, rate the bucket counters and keep
  `le` through aggregation. Native histograms require a compatible engine
  and data type. Check query warnings. Do not average per-instance summary
  quantiles to estimate a fleet percentile.

## Match the consumer

For a panel, specify the unit, query step, range and display policy for
gaps. For an alert, return only series that should be active. A comparison
with `bool` retains false matches as zero-valued series, which can still
activate alerts. Use a filtering comparison for the final threshold.
Keep alert identity labels stable during the pending period. Put varying
measurements in annotations.

For a service objective, define eligible events, failures, target and
budget period first. Compute burn rate as the observed failure fraction
divided by the allowed failure fraction. Check that long and short windows
use the same population. Avoid guessing paging thresholds.

## Verify

Check syntax, then test exact labels and values on small synthetic inputs.
Include a reset, missing data, zero traffic, a threshold tie and a recovery.
For an alert, check both pending and firing times. Inspect runtime warnings
and cost before widening a live query. Distinguish local rule tests from
verification against real telemetry and delivery to a notification channel.

Start with the [runnable HTTP example](references/http.md).
