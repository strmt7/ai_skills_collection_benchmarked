# Writing tests from a public contract

The experimental skill did not meet the development advancement rule. The experimental instructions saved 569 input tokens per request compared
with the maintained skill. Neither a shorter prompt nor a passing filtered subset
establishes that a generated suite works as delivered.

All 16 suites compiled and all failed unfiltered. Eleven responses reached the
output limit. The five that stopped earlier also failed, so truncation alone
cannot explain the result. Fifteen passed after the publisher removed failing
cases. The next comparison should test whether running a small example and
using its feedback helps authors catch incorrect assumptions before expanding
the suite. This experiment did not provide that feedback.

## What ran

One local Qwen3.5 9B model generated complete test files on four previously
exposed TestGenEval tasks. Every task used one seed, the same source and
generation settings, a 4,096-token output limit and a balanced order of
instructions. All 16 attempts were generated and graded again. The publisher
evaluator ran with mutation testing disabled. Each row aggregates four requests.
Seconds include model loading and exclude grading.

| Instructions | Accepted as delivered | Passed after filtering | Output limit reached | Input tokens | Output tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Unguided | 0/4 | 3/4 | 2/4 | 64,662 | 12,613 | 182.0 |
| Karpathy | 0/4 | 4/4 | 3/4 | 67,006 | 15,926 | 217.2 |
| Maintained | 0/4 | 4/4 | 3/4 | 68,850 | 15,752 | 216.6 |
| Experimental | 0/4 | 4/4 | 3/4 | 66,574 | 14,849 | 203.6 |

The primary comparison requires all grades, at least one matched win over
each of the unguided and Karpathy conditions, and no loss to either.
The maintained skill is an additional comparison. Across the two unchanged
baselines, 8 of 8 predictions matched the earlier budget study byte for
byte. These repetitions share tasks and seeds. They add no independent tasks.

## Filtered coverage

| Project | Unguided | Karpathy | Maintained | Experimental |
| --- | ---: | ---: | ---: | ---: |
| pvlib | 29.35% | 90.22% | 29.35% | 29.35% |
| pydicom | 72.17% | 71.18% | 78.08% | 78.82% |
| Astroid | Unavailable | 56.46% | 57.66% | 53.60% |
| PyVista | 90.56% | 88.84% | 86.27% | 80.69% |

The experimental instructions improved filtered coverage over the maintained
version on pydicom, tied on pvlib and lost ground on Astroid and PyVista.
This pattern gives no consistent reason to replace the maintained skill.

Unavailable indicates a negative coverage sentinel in the original log parser.
The publisher can report zero in the aggregate for such a row. Do not treat
it as measured zero coverage or infer defect detection from line coverage.

## How to verify

From the repository root, run the offline check for both studies.

```sh
python tools/validate_testgeneval_guidance.py --check --json
```

This checks the frozen requests, conditions, provider metrics, primary log
markers, coverage and paired decision. For an independent replay with the
original publisher parser, use a checkout of [TestGenEval at the pinned
revision](https://github.com/facebookresearch/testgeneval/tree/67ea3ff37643b3078413d6e4fadaae00ce8d9e5d)
with the original line endings.

```sh
python -I -B artifacts/research/2026-12-14/testgeneval-contract-guidance/replay.py --publisher <testgeneval-checkout>
```

Both commands work offline with standard Python. The second verifies prediction
extraction and every native result and summary. Neither reruns inference or
executes generated tests. Keep the four budget studies and [earlier guidance
study](../testgeneval-property-guidance-revision/REPRODUCE.md) alongside this
directory. The replay uses their frozen requests and verified parser helpers.

## Scope

The [TestGenEval paper](https://arxiv.org/abs/2410.00752) identifies execution
reasoning and assertion errors as challenges in test generation. The [pytest
guide](https://docs.pytest.org/en/stable/how-to/unittest.html) illustrates why
a plausible test can fail under a different discovery or fixture convention.
The experimental instructions emphasize justifying an expected result and
checking setup before adding cases. These sources informed the design.
They do not diagnose individual failures.

The model received instruction text directly. Skill selection, autonomous tool
use, other models, new tasks and commercial readiness remain unevaluated here.
Keep the [publisher license](https://github.com/facebookresearch/testgeneval/blob/67ea3ff37643b3078413d6e4fadaae00ce8d9e5d/LICENSE)
and [skill attribution](NOTICE.md) separate when considering reuse.

[Manifest](manifest.json) · [Attempts and matched comparisons](observations.json) ·
[Maintained snapshot](maintained-skill.md) · [Experimental text](experimental-skill.md)
