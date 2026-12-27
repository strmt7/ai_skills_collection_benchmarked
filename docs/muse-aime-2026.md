# AIME 2026 study plan

Does the [same reasoning guide](../benchmarks/agent-effectiveness/development/muse-reasoning-v1/check-a-derived-answer/SKILL.md)
improve Muse's exact match rate when both conditions have an explicit
answer format? The [earlier result](../artifacts/research/2026-12-26/muse-aime/README.md)
could reflect formatting alone. This tests the guide on new problems.
A comparison across years cannot identify why the 2025 score changed.

## What is fixed before collection

Use the complete [MathArena AIME 2026 split](https://huggingface.co/datasets/MathArena/aime_2026/tree/d61f486805306e6e6b5913504c07763a99e1b112),
all 30 rows in file order. Its only split is named `train`. This study
does no training. None of the 30 normalized questions duplicated a 2025
problem. Public data may already be familiar to the model.

We rejected an unrun draft based on [math-ai](https://huggingface.co/datasets/math-ai/aime26/tree/79037aebdb6580008fb960d17cb21fd3099083e3).
All keys agreed, but problems 10 and 13 differed in mathematical notation.
[MathArena documented a correction to problem 10](https://github.com/eth-sri/matharena/issues/31).
We took the entire later MathArena revision unchanged. No question was
edited, dropped or selected by model performance.

Use the [2025 EleutherAI question template](https://github.com/EleutherAI/lm-evaluation-harness/blob/65a25f43a712bceced763bcb2a1e31e16936253f/lm_eval/tasks/aime/aime25.yaml)
with the following line inserted immediately before `Answer:` in **both** conditions.

> Return only the final integer in ASCII digits with no leading zeros, explanation or markup.

Prepend the guide and two line breaks only in the guided condition.
Use one fresh user message per request, no prior messages, examples,
tools or model judge. Keep the shared Muse profile, reasoning effort
and 4,096-token cap unchanged. This local adaptation does not reproduce
the MathArena leaderboard or the harness's generation settings.

Keep each pair adjacent. Before inference, one uniform draw without
replacement selected 15 of 30 positions to start with guidance. The
zero-based positions are `0 3 5 6 8 9 10 14 18 19 20 21 22 23 24`.
We retained this draw across the source correction. Do not redraw it.

- Frozen plan SHA-256 `41ab3218230fc72d136c597a17625cb09eb5de4bf1ea1c8aeebffb679c934457`
- Ordered user messages SHA-256 `8317d194557c053e550cf43dd62d3f05e82e40f6f6822a637fdcf4b1e9c7be3e`
- Guide SHA-256 `691ac03b4605be4045f2776045ce4abe855b7b4aa0e2d33940cd3436b68e4f33`

## Scoring and decision

Score once after all 60 requests. No retries for a better answer or early
stopping on results. Keep truncated and empty replies as delivered.
Withhold the full score if any assignment is missing, duplicated or
unverifiable. Check the [request boundaries](muse-benchmarks.md#offline-replay)
and report interruptions and cache observations. A shared server does
not guarantee independent cold starts.

The single primary outcome is the unchanged [EleutherAI exact-match scorer](https://github.com/EleutherAI/lm-evaluation-harness/blob/65a25f43a712bceced763bcb2a1e31e16936253f/lm_eval/tasks/aime/utils.py).
Report both percentages, guided-only wins, baseline-only wins, both
correct, both incorrect and the change in percentage points over all 30.
Show outcomes by first condition, truncations and token totals.

Use the [exact two-sided randomization test](../tools/_paired_randomization.py).
Under the sharp null that assignment changes no response outcome,
hold chronological outcomes fixed. Count how many of the 155,117,520
balanced assignments yield an absolute net win count at least as large
as observed. Divide by the total, including the observed assignment.
[Randomization inference](https://methods.egap.org/guides/analysis-procedures/randomization-inference_en.html)
depends on the actual assignment mechanism. Carryover between requests
could invalidate a direct-effect interpretation.

We chose a practical threshold of three net wins (10 percentage points)
and a two-sided p-value below 0.05 to justify replication. This rule
is specific to this experiment. Even a positive finding would need
replication before changing a default. A small trial can miss real effects.

Report two secondary measures separately after trimming outer whitespace.
Format compliance requires `0` or a nonzero ASCII digit followed by zero
or more ASCII digits. Literal correctness requires the exact decimal key.
Neither changes the primary grade. These measures cannot establish that
a correct answer came from better reasoning.

## Reconstruct the public messages

MathArena (Dekoninck et al., [2026](https://arxiv.org/abs/2605.00674))
lists [CC BY-NC-SA 4.0](https://huggingface.co/datasets/MathArena/aime_2026/blob/d61f486805306e6e6b5913504c07763a99e1b112/README.md).
Keep this noncommercial research dataset outside the repository and
distribution packages. No permission for commercial use is assumed.

Save the [30 public rows](https://datasets-server.huggingface.co/rows?dataset=MathArena%2Faime_2026&config=default&split=train&offset=0&length=30)
as `rows.json` in a fresh private directory. The API can change. If it
does, use the [pinned Parquet file](https://huggingface.co/datasets/MathArena/aime_2026/blob/d61f486805306e6e6b5913504c07763a99e1b112/data/train-00000-of-00001.parquet)
(SHA-256 `ae72853349a46c5f08666feb42db2d09fb4ac4fd4768c726b29702df21c7768e`)
and supply each record as `item["row"]` in original order. Both transports
were checked for identical fields. Only the index field is renamed.

```python
from hashlib import sha256
from pathlib import Path
import json

rows = json.loads(Path("rows.json").read_bytes())["rows"]
lines = []
for item in rows:
    row = item["row"]
    entry = {"id": row["problem_idx"], "problem": row["problem"], "answer": row["answer"]}
    lines.append(json.dumps(entry, sort_keys=True, ensure_ascii=False, separators=(",", ":")))
data = ("\n".join(lines) + "\n").encode()
if sha256(data).hexdigest() != "16af8ab3685579570b803b34eafe165ebe964335d67be07e78590f9e054bd4cb":
    raise ValueError("Unexpected split or serialization")
with Path("aime2026.jsonl").open("xb") as output:
    output.write(data)
```

Add the linked `aime25.yaml`. The message verifier needs only these two
files. Put the linked `utils.py` beside them for all controller commands,
including freeze and progress. Use separate directories for each year.

Use the [AIME controller](muse-benchmarks.md#aime-2025-protocol) with
`--study aime26` for `freeze` and `progress`. Check both fingerprints
above before collection. For the [replacement run](../artifacts/research/2026-12-27/muse-aime26/recovery.md),
use the combined audit and scorer below. Adding `--score` grades the
same response bytes only after the entire audit passes.

Keep the readiness control at position 000 and the 60 assignments
at 001 through 060. Each `NNN.attempt.json` records `run_id`,
`position`, `plan_sha256`, `request_sha256`, `profile_revision`
and `start`. The corresponding `NNN.meta.json` repeats these fields
and adds `end`, `elapsed_ms`, `resolved` and `response_sha256` for
`NNN.response.json`. Use timezone-aware timestamps. Keep all records
private. Extra attempts, retries, missing records, mixed runs or
overlapping requests invalidate the comparison.

```powershell
python tools/verify_muse_inputs.py --study aime26 --assets $inputs --json
python tools/audit_muse_isolation.py --study aime26 --assets $inputs --directory $study --responses $responses --json --score
```
