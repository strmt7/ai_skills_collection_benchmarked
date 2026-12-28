# Which Python guides fit the available actions?

An agent can inspect a defect without being able to write or run a test.
The installed library now distinguishes those activities for three more
guides. [Installation instructions](../../../../docs/installation.md#choose-a-procedure-before-acting)
explain how to request them.

| Guide | Inspect | Add cases | Check existing cases |
|---|---|---|---|
| [Python settings](../../../../included/improved/skills/python-config-precedence/SKILL.md) | Trace precedence | Remove the winning source | Observe the caller |
| [Pydantic updates](../../../../included/improved/skills/pydantic-partial-updates/SKILL.md) | Trace field presence | Contrast omission and reset | Reload stored state |
| [FastAPI routes](../../../../included/improved/skills/fastapi-router-contracts/SKILL.md) | Trace the mounted route | Vary a single input | Check the response and later read |

Each procedure needs access to code and tests. Authoring needs test
write access. Execution needs a suitable test runner. The declarations
do not authorize editing production code, contacting live services or
using production data.

## What we verified

We compared a verified 128-guide installation of the previous revision
with the candidate library. All three requests were unavailable before
the change. Each now returns the expected procedures for inspection,
authoring and execution. All three abstain if only code can be read.

Across all 256 combinations of eight actions, each inspection procedure
was eligible in 64 combinations. Authoring and execution each qualified
in 32. No other guide changed eligibility. A larger eligible set can
still change ordinary ranking. We checked the examples in direct, inline
and library layouts. See the [observations](observations.json) for the
source identities, requests and individual counts.

## What can still go wrong?

We reused the [earlier controls](../../2026-12-27/existing-test-repair/controls.json)
with permission to read and edit code, read tests and run them. No
problem or answer text was used to write the topic declarations.

| Suggestions using `--recommend` | Previous | Procedures alone | Procedures with topics |
|---|---:|---:|---:|
| 60 standalone math questions | 0 | 2 | 0 |
| Four repository issues | 1 | 1 | 1 |

Ordinary search offered a guide for all 60 math questions in every
version. One of the three newly available guides came first 52 times.
For recommendations, the final revision requires an explicit technology
name on these guides. The same issue received the same suggestion as
before. We did not judge its relevance here.

We also removed the technology names from each of the three requests.
All three recommendations disappeared. Adding the name in a sentence
that **excluded** the technology restored all three. The matcher sees
the words and cannot establish intent. Read the actual task before
using a guide.

These checks informed development. They cannot establish accuracy on
new tasks or an effect on Muse. The [Agent Skills specification](https://agentskills.io/specification)
describes the portable compatibility field. The procedure and topic
filters belong to this installed library. Follow the [description
evaluation guidance](https://agentskills.io/skill-creation/optimizing-descriptions)
when testing activation with an agent.
