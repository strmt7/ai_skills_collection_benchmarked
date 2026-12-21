# Two editing examples

## A tutorial for someone importing a CSV file

### Count records when a field spans two lines

A two-row export can occupy four lines. In this example the first line
contains the headings, and the quoted note in the first record continues
onto the next line. Counting lines and subtracting one would give three
records.

Save the following as `count_records.py` and run `python count_records.py`
with Python 3.11 or later. It uses only the standard library and an
illustrative in-memory export.

```python
import csv
from io import StringIO


def count_records(text):
    rows = csv.reader(StringIO(text, newline=""), strict=True)
    if next(rows, None) != ["id", "note"]:
        raise ValueError("Expected id and note columns")
    count = 0
    for row in rows:
        if len(row) != 2:
            raise ValueError(f"Expected two fields in record {count + 1}")
        count += 1
    return count


if __name__ == "__main__":
    sample = 'id,note\n1,"first line\nsecond line"\n2,"one, two"\n'
    print(count_records(sample))
```

You should see `2`. The comma in the second note stays inside that field.
Remove the quotes around `one, two` and run the script again. The parser
now returns three fields for record 2. The width check rejects it with
`ValueError: Expected two fields in record 2`.

This example expects exactly the two named columns in that order. A header
alone yields zero records. A blank record fails the width check. Decide how
your import should handle blank records before applying the same rule.

## A measurement edit for a release note

Suppose a team runs the same 200 examples before and after a change. The
first run passes 180 and the second passes 190. Both runs score every case.

**Draft** — “The update made developers 50% more productive.”

**Revision** — “On the same 200 examples, the pass rate rose from 90% to
95%. Failures fell from 20 to 10. We didn't measure developer time.”

The five percentage point increase and the 50% drop in failures use
different denominators. Neither count reveals whether any previously
passing cases regressed. Check the paired outcomes before claiming that
the change preserved every prior success.
