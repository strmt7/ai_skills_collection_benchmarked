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
