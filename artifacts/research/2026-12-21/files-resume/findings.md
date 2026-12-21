# Resuming an Azure Files snapshot listing

The original direct-child loop distinguishes directories from files. A
recursive streaming walk can return useful paths before a later request
fails. Replaying a late failure and then restarting the walk returned the
first two paths twice. The service response also changed the SDK's next
page request from 256 entries to 3. Neither page length nor the number of
files produced tells a caller whether the listing finished.

The maintained inventory requests one page at a time, carrying the exact
marker for each directory. It commits new files, pending children and the
next marker together. The test data includes an empty intermediate page,
the same opaque marker in different directories and a literal percent escape.
Tests use azure-storage-file-share 12.27.1 with synthetic XML and real SQLite.

In a separate Windows check, one process saved two pages. A second exited
inside a transaction after inserting the next file and before removing the
pending directory. A third reopened the database, saw only committed rows,
retried that page and completed the remaining work. SQLite reported a clean
integrity check. Reopening the complete inventory issued no more requests.

Run `python -B -m pytest -n 0 -q tests/skill_sdk_replay.py -k files` with
Python 3.14 and uv for the SDK and database tests. Those tests inject a
checkpoint failure using a SQLite trigger. They do not terminate a process.
The checks cover a single writer and a fixed snapshot. They do not establish
live Azure behavior, crash durability under power loss or model performance.
