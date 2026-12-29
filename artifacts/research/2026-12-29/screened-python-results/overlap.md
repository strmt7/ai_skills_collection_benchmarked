# Which SRA-Bench tasks are new?

**The software section contributes zero new tasks.** All 1,140 rows
from the [SRA-Bench release](https://huggingface.co/datasets/WeihangSu/SRA-Bench/tree/6143f2634eb284955ce312213bac24b582d039f3)
match the BigCodeBench input already used here. The other five sections
were outside this check. Do not count SRA-Bench as an additional
independent suite for the software section.

The [paper](https://arxiv.org/abs/2604.24594) distinguishes retrieving
a skill, deciding to use it and completing the task. This is a useful
way to diagnose loss of performance. An annotation that points to the
publisher's skill does not establish that one of our guides applies.

## Repeat the overlap check

Use Python with PyArrow. Keep both inputs outside the checkout.
Pass the pinned `instances/bigcodebench.json` first and the existing
[BigCodeBench parquet](../publisher-bigcodebench/README.md) second.
Run the following as a local script. It compares exact field values,
preserves duplicate counts and executes no publisher code.

```python
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def verified(path, digest):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected input")
    return data


source = verified(sys.argv[1], "0ed01363e2c93134cf8696fea47b6d640f32f0d7ae9d7b478a05595c3f5ae788")
original = verified(sys.argv[2], "d9a4965821c9507ebdfb551c288656b2d5fe553234f5183044333ca8a4018267")
columns = ["instruct_prompt", "code_prompt", "test", "entry_point"]
table = pq.read_table(pa.BufferReader(original), columns=columns, use_threads=False)
left = Counter(tuple(row[k] for k in columns) for row in table.to_pylist())
right = Counter(
    (row["question"], *(row["eval_data"][k] for k in columns[1:]))
    for row in json.loads(source)
)
if left != right:
    raise ValueError("Different tasks")
print(sum(left.values()), len(left), Counter(left.values()))
```

The check returns 1,140 rows and 1,139 distinct combinations. One
combination occurs twice. Keep both identities together when assigning
related tasks. Comparing only the formatted prompt, a row number or the
new identifier can miss this overlap.
