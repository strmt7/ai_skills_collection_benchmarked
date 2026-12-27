# Can an available procedure be irrelevant?

Yes. On this [installed library](../../../../docs/muse-lookup.md),
declaring only code reading and code search left one eligible procedure
for tracing callers. Five guides needed other actions. The other 122
did not declare their requirements. Only six of the 128 installed
choices participated in this filter.

As a negative control, consider an editor that can read code and search
files even when the user asks a standalone math question. The original
AIME problems supply the inputs. No question requires locating an
existing implementation in a project. No model or answer key enters
the ranking.

| Whole problem statement | Queries | Suggested the caller-tracing guide | With ``--focused`` |
|---|---:|---:|---:|
| AIME 2025 | 30 | 30 | 0 |
| AIME 2026 | 30 | 30 | 0 |
| Earlier PHP-CS-Fixer issues | 4 | 4 | 0 |

We also checked the installed command against the library function on
all 128 calls. [Results and fingerprints](routing.json) cover only this
configuration. These are **suggestions**, not model selections. The
agent in the earlier AIME studies never received this search result.
The four repairs can involve source lookup. Whether this procedure
improves a repair is a different question.

With one eligible choice, any positive lexical match puts it first.
The optional focused mode requires a name or description hit and matches
for a majority of distinct query terms. Whole issues can contain examples,
paths and identifiers absent from a general guide. A strict filter can
return no results on real coding requests too. These observations cannot
establish precision or recall in ordinary use.

## Advice for applications

Decide which operation the task needs before offering guidance.
If you cannot name one, let the agent proceed without a guide. When
lookup is relevant, search for the specific operation and inspect the
returned description, required actions and current stage. Keep the
original request intact for execution. Never use a first-place result
alone as permission to insert instructions.

## Repeat the comparison

Use the [frozen package and original issue inputs](../../../../docs/muse-lookup.md).
Prepare the two pinned JSONL files as in the
[2025](../../2026-12-26/muse-aime/README.md) and
[2026](../../../../docs/muse-aime-2026.md) studies. Run this Python
example from the repository root with ``tools`` on the import path.
Pass the archive, installed root, SWE-bench Multilingual Parquet file
and the 2025 and 2026 JSONL files as five arguments in that order.
Use the study's Python environment. No requests are submitted.

```python
import sys
from pathlib import Path

import muse_aime
import muse_lookup as lookup
from _muse_pair import encode, pinned, sha256
from _trial_transcript import strict_json

archive, installed, issues, year25, year26 = map(Path, sys.argv[1:])
report = strict_json(Path("artifacts/research/2026-12-27/muse-lookup/routing.json").read_bytes())
plan, _, cases = lookup.cohort(report["plans_sha256"])
library = lookup.Library.verify(archive, installed, plan["package_manifest_sha256"])
assert library.digest == report["manifest_sha256"]
queries = {}
for year, path in (("aime25", year25), ("aime26", year26)):
    name, _, files = muse_aime.sources(year)
    queries[year] = [row["problem"] for row in muse_aime.frame(pinned(path, files[name]))]
queries["issues"] = [
    lookup.repair.project_issue(issues, key, cases[key]["inputs"]["base_commit"], cases[key]["issue_sha256"])
    for key in plan["plans"]
]
for family, texts in queries.items():
    expected = report["observations"][family]
    assert len(texts) == expected["queries"] and sha256(encode(texts)) == expected["inputs_sha256"]
    records = []
    for query in texts:
        hits = []
        for focused in (False, True):
            result = lookup.search.search(
                installed, query, exact=False, details=True, limit=1, can=report["actions"],
                focused=focused, explain=True,
            )
            assert result["availability"] == report["availability"] and not result["more"]
            match = result["matches"]
            if match:
                assert match[0]["entrypoint"] == f"library/skills/{report['only_eligible']}/SKILL.md"
            hits.append(match)
        regular, strict = hits
        records.append([len(regular), len(strict), regular[0]["overlap"] if regular else None])
    assert sha256(encode(records)) == expected["results_sha256"]
    assert sum(r[0] for r in records) == expected["matches"]
    assert sum(r[1] for r in records) == expected["focused_matches"]
    print(family, len(texts), expected["matches"], expected["focused_matches"])
```
