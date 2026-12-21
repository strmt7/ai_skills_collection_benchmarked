# Check HTTP logs and latency

[Eight synthetic lines](events.txt) include an invalid JSON record,
an absent status, a nonnumeric status and a code outside 100 through 599.
The [query file](queries.logql) contains one complete query per line.
The example assumes integer milliseconds with a literal `ms` suffix,
at most nine digits, and no competing stream labels named `code`,
`elapsed` or `rid`.

## Inspect the log pipeline

From this directory, run the first three queries separately with
LogCLI 3.7.11 and a POSIX shell. This command runs the first query.

```sh
logcli query --stdin --quiet --output=raw --limit=100 "$(sed -n '1p' queries.logql)" < events.txt
```

Change `1p` to `2p` or `3p` for the other two. Standard input exercises
the line pipeline. It cannot verify stream selection, timing or metric
queries.

| Line | Expected result |
| --- | --- |
| 1 | Server errors with IDs `bad` and `edge` |
| 2 | Invalid status with IDs `invalid`, `missing` and `out` |
| 3 | Malformed line `not-json` |
| 4 | One series for app `api` with count 2 |
| 5 | One series for app `api` with mean 0.3 seconds |

## Verify the metrics

Use a fresh disposable Loki instance. Ingest each line once into a single
stream labeled `app="api"`, one second apart. Run the final two queries
as instant queries one second after the last event. An existing stream
with the same label could change both results.

The valid status codes select four events. One has duration `oops`.
The other three carry 100, 300 and 500 milliseconds. The duration filter
prevents an invalid value from affecting the average. On Loki 3.7.11,
removing just this filter returned 0.225 seconds even with the error
filter after conversion. Removing both checks produced a pipeline error.
Recheck on the deployed version. If the producer can emit fractional
seconds or other units, adapt the input contract and examples together.
