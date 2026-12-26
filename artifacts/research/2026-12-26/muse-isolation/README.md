# Did the baseline receive any skill text?

**We verified the recorded request bodies. Server memory erasure remains unverified.**
Each baseline request contains one user message built from the publisher's
task and its recorded delivery instructions. The other condition prepends
one guide and two newlines. No previous answer, assistant message,
conversation handle, tool definition or extra instruction appears in the
recorded requests. This audit cannot inspect server configuration or
attest independently to the bytes received by the server.

The [private audit](../../../../tools/audit_muse_isolation.py) reconstructed
each complete request from the original assets and guide. It checked the
ordered request and response hashes, distinct response IDs, chronological
starts and a consistent recorded profile revision within each study.
The runtime's input token count equals the sum of its cached and newly
processed tokens. Both reported cache counters agreed on every reply.

## What the counters show

The extra input column gives the number of tokens the guide added and
how many pairs showed that difference. A switch is a baseline request
immediately after a guided one **in our recorded order**. The host was
shared, so other traffic could have run between them. The last column
reports cached tokens on the separate one-word readiness control.

| Study | Pairs | Extra input tokens by pair count | Switches | Zero cached | Most cached on a switch | Control |
|---|---:|---|---:|---:|---:|---:|
| EvalPlus | 24 | 346 in 24 | 17 | 5 | 138 | 138 |
| GSM8K and BBH | 16 | 172 in 16 | 9 | 1 | 138 | 138 |
| IFEval pilot | 12 | 141 in 12 | 6 | 4 | 138 | 0 |
| IFEval follow-up | 28 | 127 in 28 | 14 | 8 | 138 | 0 |
| AIME 2025 | 30 | 172 in 30 | 15 | 8 | 138 | 0 |

[Public counters](cache.json) include both directions and all requests.
Histogram keys are token counts. Values are the number of observations.
Across 61 switches, 26 baseline requests reported no cache reuse,
four reported 30 tokens and 31 reported 138 tokens. The readiness
control also reported 138 tokens twice. None of the 124 switches in
either direction exceeded 138 cached tokens. The guide added the same
number of input tokens on every pair within a study.

## What remains unknown

[Prefix caching](https://docs.vllm.ai/en/stable/features/automatic_prefix_caching/) can reuse work on an
identical start of a request. With [causal attention](https://huggingface.co/docs/transformers/en/cache_explanation),
later text does not change how earlier tokens were represented. These
references explain the mechanism in general. They do not establish the
implementation or contents of this runtime's cache.

Cache counts do not identify individual tokens. They cannot prove that
a cached prefix matched exactly, that the server used no additional
state or that a previous request had no numerical effect. Keep these
results separate from a cold-start experiment. A stronger control would
require documented support for independent, verifiable context resets.
The shared server was left in place throughout.

## Recheck

Anyone with the public assets can [verify the message sequence](../../../../docs/muse-benchmarks.md#verify-the-tasks-without-a-model).
An operator with the private, unmodified run files can also verify the
full requests and counters. Use the same study name and asset directory
with both commands. The private replay also needs the unscored control
at position zero.

```powershell
python tools/verify_muse_inputs.py --study $name --assets $assets --json
python tools/audit_muse_isolation.py --study $name --assets $assets --directory $frozen --responses $responses --json
```

The public totals let readers check the arithmetic. They cannot replace
the private records for an independent audit of model execution.
