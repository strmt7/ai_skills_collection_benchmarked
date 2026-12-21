---
name: logql-generator-current
description: Build or debug Grafana Loki LogQL queries for log search, JSON and logfmt parsing, HTTP errors, rates and latency metrics. Verify stream selection, parser errors, numeric conversion, label cardinality and aggregation against sample events.
license: Apache-2.0
---

# Build a LogQL query

Identify the question, Loki version, time interval, stream labels and
expected result. Distinguish matching log lines, event counts, rates and
numeric samples. Check one representative event and one counterexample.
Use fictional records for shared examples. Keep real logs, identifiers
and connection details private.

## Build the pipeline

1. Choose indexed labels from the actual deployment. Start with a narrow
   time range. Check whether a field belongs to the stream, structured
   metadata or the line itself. Use a cheap early line filter only when
   it cannot discard valid records through formatting or escaping.
2. Parse only the fields needed. Alias nested fields explicitly and check
   the result for collisions with existing labels. Inspect malformed lines
   separately. A successful parse can still leave a required field absent.
3. Validate field shape and units before numeric conversion. A failed
   numeric comparison can retain the line with an error label. Inspect
   errors after each stage that can create them. Filter errors before a
   metric aggregation and again after unwrapping if conversion can fail.
   Verify the denominator with malformed input present.
4. For log results, format only after filtering. For metrics, choose a
   range that matches the question. A window count and a per-second rate
   have different units. An unwrapped latency average weights events.
   Avoid averaging per-stream averages across unequal traffic.
5. Keep only the grouping labels the reader needs. Request IDs, raw paths
   and message bodies can create a series per event. Compare matching label
   sets before dividing. Explain missing series and zero denominators.

## Check the result

Compare returned lines, output labels, units and aggregate values with
hand calculations. Check a boundary value, an empty interval and invalid
records. Test log pipelines offline when possible. Verify metric queries
on the target Loki version with an isolated dataset before using them in
a dashboard or alert. Report the scope of the test and any data excluded.

See the [HTTP query walkthrough](references/http.md) for a small dataset,
five queries and expected outputs.
