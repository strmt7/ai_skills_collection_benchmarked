# HTTP error ratio by job

Assume one deployment, a request counter split by HTTP status code, and
complete reporting of every response. Here the eligible population includes
three-digit codes from 100 through 599. Only 5xx responses count as failures.
The example uses a one-minute scrape and rule interval and a five-minute
rate window. The threshold is illustrative.

Run these commands from this directory with a compatible Prometheus
`promtool` binary. The example was checked with version 3.17.0.

```text
promtool check rules rules.yml
promtool test rules test.yml
```

[The recording rules](rules.yml) aggregate rates per job. Multiplying the
total by zero supplies a labeled fallback for jobs without a 5xx series.
The denominator filters out idle jobs while retaining the actual positive
rate. A separate availability signal is necessary if a missing series
might reflect failed instrumentation. Check unexpected status labels
separately before relying on the denominator.

[The tests](test.yml) require zero for a healthy job, no ratio for idle
or unclassified traffic, and exactly 0.1 for six failures per sixty requests.
Only the job above 0.1 may fire after two minutes. A second case resets
one replica while another keeps growing. At five minutes the per-replica
rates sum to 1.75 requests per second.

To check the alert test, change the final comparison in a disposable copy
to `> bool 0.1`. Syntax still passes. The firing check fails because both
the healthy and threshold jobs now appear in the alert result.
