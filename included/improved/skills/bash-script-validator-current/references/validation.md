# Verify a compressed record search

The [Bash example](../scripts/has-record.sh) uses GNU gzip and GNU grep
on Linux. It reads a regular file containing gzip-compressed, LF-delimited
text. The search string is one nonempty literal line. Matching is exact
and case-sensitive. An unterminated final line is still a record.

From the skill directory, run `bash -n -- scripts/has-record.sh` and
`shellcheck --norc -s bash scripts/has-record.sh`. To exercise a data
error, run the following with Python 3 on Linux.

```python
import gzip
import subprocess
import tempfile
from pathlib import Path

script = Path("scripts/has-record.sh").resolve(strict=True)
with tempfile.TemporaryDirectory() as work:
    source = Path(work) / "-example records.gz"
    data = gzip.compress(b"ready\n" + b"pending\n" * 65536 + b"last")
    for damaged in (False, True):
        sample = bytearray(data)
        if damaged:
            sample[-8] ^= 1  # Change the gzip checksum, keeping the data intact.
        source.write_bytes(sample)
        for key in ("ready", "last", "absent"):
            result = subprocess.run(
                ["bash", "-e", script, key, source.name],
                cwd=work, capture_output=True, timeout=10,
            )
            expected = 2 if damaged else int(key == "absent")
            assert result.returncode == expected
            assert not result.stdout
            assert bool(result.stderr) == damaged
```

On valid input, a match returns 0 and absence returns 1. A bad checksum
returns 2 in either case. The error branch inspects both stage statuses
because grep can return 1 for no match while gzip also returns 1 for a
damaged file. Only a successful producer makes absence trustworthy.

Avoid `grep -q` for this contract. On a large file it can close the pipe
before gzip finishes. The example redirects grep's output instead, so
the reader continues to consume input. That extra work is intentional.
For a different contract where finding any match is sufficient, specify
whether early termination and unread trailing data are acceptable.

## Check the published file

For a command that promises to replace a report only on success, use a
disposable directory. Start each failure case with a known good report,
keep an independent copy and compare the bytes after the command exits.
Also try an absent destination. Inspect the directory for staging files.

| Input or failure | Check in addition to the exit status |
|---|---|
| Valid empty stream | A successful empty result replaces the old bytes if emptiness is allowed. |
| Bad checksum after complete records | The reader fails even if the downstream sort succeeds. No new report appears. |
| Consumer writes a prefix and fails | Neither a prefix nor an empty file replaces the old report. |
| Destination is a directory | No file is moved inside it. |
| Rename fails | The old report stays readable and the staging file is cleaned up. |

Capture stage statuses before logging. A consumer failure can close the
pipe and cause a second failure upstream. Compare both diagnostics before
assigning blame. If the writer was interrupted near the rename, inspect the
actual destination before retrying. The exit code alone cannot say whether
the rename happened.
