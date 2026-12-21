# Why two reliability reports disagree

This fictional example uses three records.

| Record | What it reports |
| --- | --- |
| A. Service log, April, import jobs | 120 jobs started. 108 succeeded on the first attempt. Nine more succeeded after retry. Three failed. |
| B. April status digest | Repeats A's 90% first-attempt success figure. |
| C. April billing extract | 117 of the 120 jobs eventually completed. No retry counts are recorded. |

## If the reader needs to know whether retries matter

In April, 108 of 120 jobs succeeded on the first attempt (90%, A).
Counting retries, 117 of 120 completed (97.5%, A and C). Nine jobs
succeeded on a subsequent attempt (A). The difference is 7.5 percentage
points. The log does not say how long those jobs waited.

B repeats A. It provides no additional observation. C agrees on the
completion count but cannot corroborate the first-attempt rate. Check
whether C is produced from the same log before calling it independent.

A reviewer deciding whether jobs meet a deadline still needs completion
timestamps. An eventual success rate alone cannot answer that question.
