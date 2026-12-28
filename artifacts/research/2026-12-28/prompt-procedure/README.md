# Can an agent use the Python guide without a checkout?

The [maintained guide](../../../../included/improved/skills/python-ordered-work/SKILL.md)
now includes a procedure for working from a function description alone.
Previously all three procedures required both project code and tests.
A task that provides only a signature and examples cannot grant those actions.

## Try it in an installed maintained library

```sh
python -I -B library/find --task "Python sequence with duplicate values" --can read-prompt --recommend --details
```

Open the returned wrapper and follow `reason-from-spec` if it fits.
Predict the effect of changing one input before tracing the code. If the
task requires verifying behavior in a project, obtain the relevant evidence
before claiming it works. The lookup never grants access.

## What reached the agent?

We replayed the 48 previously assigned EvalPlus tasks from the
[initial comparison](../../2026-12-26/muse-pairs/README.md) and
[installed comparison](../../2026-12-27/muse-python-transfer/README.md).
The two views below reuse the same tasks. Only the second includes
the original function-writing instructions. Neither includes a guide,
answer or test in the query.

| Query with only `read-prompt` | Python guide offered | First result unavailable |
| --- | ---: | ---: |
| Publisher description | 0/48 | 48/48 |
| Complete unguided request | 2/48 | 46/48 |

The installed command can now offer the guide, but seldom does so on
these requests. It offered nothing on 60 math problems, 40 instruction
following tasks and four repository issues. The absence of a recommendation
does not establish that no guide could help. The [policy](../../../../docs/installation.md#choose-a-procedure-before-acting)
checks only the top result. Browsing may return different suggestions.

The original 152 queries also ran with code and test read access,
production editing and test execution. Those decisions, selected IDs
and procedure lists matched the preceding installation. We verified all
512 combinations of the nine actions for the Python guide. The installed
command and the library code agreed across both permission profiles on
212 requests each, including 12 local controls. Local controls test the
interface only.

## Reproduce the two Python rows

Use the [pinned EvalPlus assets](../../2026-12-27/muse-python-transfer/README.md)
and an extracted maintained library. Run the snippet from the checkout
with the archive directory and library root as the two arguments.
It reads only the two registered cohorts and prints counts.

```python
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path("tools").resolve()))
from _installed_search import search
from muse_evalplus import PREFIX, SKILL, problems, transfer_tasks

assets, root = map(Path, sys.argv[1:])
tasks = [*problems(assets).values(), *transfer_tasks(assets).values()]
for prefix in ("", PREFIX):
    outcomes = Counter()
    for task in tasks:
        result = search(root, prefix + task["prompt"], exact=False, limit=1,
                        details=True, can=["read-prompt"], recommend=True)
        for match in result["matches"]:
            assert match["id"] == SKILL and match["procedures"] == ["reason-from-spec"]
        outcomes[result["decision"]] += 1
    print(outcomes)
```

This is an offline discovery check. It measures neither relevance nor
model accuracy. In the next live comparison, freeze the instructions and
record selection, delivery and outcomes separately. Retain every assigned
task even when the library declines to suggest a guide. Do not select
test tasks according to what the current search ranks first.
