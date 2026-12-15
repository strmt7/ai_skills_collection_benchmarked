# Can a single revision rescue a generated file?

**No file passed in 20 attempts.** Eight stopped during collection. Twelve
ran tests and failed. All 16 matched comparisons with the experimental
instructions were ties on failure, across just four tasks. The experimental
instructions and ordinary prompt produced the same extracted file on every
task. Three of these four files were unchanged from the draft.

## Verify the result

Run from the checkout with Python 3.11–3.14.

```sh
python -I -B artifacts/research/2026-12-15/testgeneval-revision-feedback/replay.py
```

This offline command reads the [original files and runs](../testgeneval-intact-files/REPRODUCE.md),
reconstructs each request and checks the ordered responses and execution
records against the [registration](study-registration.json) and
[completion record](completion.json). It compares the recalculated results
with [all 20 observations](observations.json). It runs neither the model
nor generated code. Keep the parent studies in place.

## Comparison

Each project supplied the unguided draft from the second generation study.
Qwen3.5 9B (Q4_K_M) received the original task and that same draft in each
of five fresh requests. Four requests included the same pytest phase totals,
bounded failure locations and exception classes, and syntax error line
when available. SR omitted those diagnostics. The model could use no tools.
The [protocol](protocol.md) and [candidate](candidate.md) were fixed before
generation. The registration is a local record without an external timestamp.

| Arm | Instructions | Diagnostics | Unchanged | Collection errors | Passed | Input tokens | Output tokens |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| B0 | Ordinary | Yes | 3 | 1 | 0/4 | 79,521 | 12,617 |
| BK | Karpathy-derived | Yes | 0 | 2 | 0/4 | 81,865 | 12,619 |
| BC | Maintained | Yes | 2 | 1 | 0/4 | 83,709 | 12,730 |
| BR | Experimental | Yes | 3 | 1 | 0/4 | 81,161 | 12,617 |
| SR | Experimental | No | 0 | 3 | 0/4 | 80,419 | 12,735 |

Tokens are provider totals over four requests per arm, excluding the cost of
the original drafts. Every Astroid and PyVista response reached 4,096 output
tokens. Every pvlib and pydicom response stopped earlier. The model ran
serially with one seed per task, a rotated order and a 240-second request
limit. There were no missing slots or retries. The BR versus SR comparison
isolates the availability of the diagnostic text for this one candidate.
It cannot distinguish a general feedback effect from an interaction with
this prompt, budget or model.

## What the archive establishes

`trial.zip` contains each plan, response, receipt and the native records
for 44 executions. Each project ran six controls and five complete revisions
in separate testbeds. The controls covered success, mixed results, no tests,
collection error, all skipped and setup failure. Replay checks the input
packet, process exit, observer events, terminal totals and cleanup. An exit
of zero with no passing test calls earns no pass. The same observer and
testbed limitations as in the original runs apply.

The registration hashes the preparation and controller inputs. Replay
checks the recorded requests and outputs. It does not recreate private
controller state or independently attest the original host. Plan fields
inherited from the initial study identify its inputs. The collection
revision for the follow-up is in [review.json](review.json).

Matching syntax trees for functions whose names start with `test` are a
structural diagnostic. Null counts mean a file could not be parsed.
A changed fixture can alter an unchanged test. Fewer failures can also
mean fewer cases ran. Behavioral retention and defect detection remain
unmeasured. Keep this candidate experimental and these four previously
exposed tasks out of confirmation. See [reuse terms](NOTICE.md).
