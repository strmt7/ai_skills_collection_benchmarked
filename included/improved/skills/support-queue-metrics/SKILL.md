---
name: support-queue-metrics
description: Use only on explicit request. Compute support ticket backlog, closure counts and first reply times from event histories. Reconcile reopened cases and report gaps.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Reconcile a support queue

Use only on explicit request.

Agree on the queue, time zone and two cutoffs. Include the start and exclude
the end. Convert local boundaries separately to UTC. Record the source,
filters, last page and extraction time. A creation-date query alone misses
older work. Include opening inventory and changes to prior tickets.

## Separate balances from activity

Count unresolved tickets just before each cutoff. Define which states count
as unresolved. Count transitions into and out of that set, including every
reopening. Check that opening plus creations and reopens minus closures
equals closing for a fixed queue. For transfers, merges or deletions show
additional flows or leave the difference unexplained. Do not silently force
the totals to agree.

A ticket closed twice and reopened once contributes two closures and one
distinct ticket closed at the end. To report first response, start with
tickets created in the window. Find the first public human reply before
the cutoff. Exclude bots and private notes. Show unanswered counts beside
the observed median. For resolution time, specify first or final close,
calendar or staffed hours and the treatment of unresolved work.

## Reproduce the numbers

The optional [queue calculator](examples/queue_metrics.py) uses only Python.
Pass complete histories to `measure(histories, start, end)`. Use integer UTC
seconds and pairs of ticket ID and ordered event list. Resolve ties using
source sequence. Map events to `create`, `reply`, `close` and `reopen` only
after deduplicating by event ID. A reply alone never changes status.

For example, `measure([("A", [(0, "create"), (12, "close"), (14, "reopen")])], 10, 20)`
starts and ends with one open case. Use the calculator only for a fixed
queue with complete transitions. It cannot detect omitted tickets.

Label samples with selection method and coverage. Count each tag once per
ticket and explain overlap. Compare equivalent periods only. For a requested
spreadsheet update verify the workbook and range by ID, preview the cells
and read back the approved write. A matching title alone is ambiguous.
