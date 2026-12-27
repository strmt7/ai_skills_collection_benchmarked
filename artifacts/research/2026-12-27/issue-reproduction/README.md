# Which checks would have caught the failed repairs?

We replayed all eight attempts in the [installed guide study](../muse-installed/README.md).
**Two of five submitted edits passed both the public examples and the
targeted project tests. Only one of those two resolved the issue.**
These checks can guide a repair. The publisher's independent evaluation
still determines the benchmark result.

| Issue | Guide | Public examples on draft | Public examples on final | Targeted tests on final | Publisher resolved |
| --- | --- | --- | --- | --- | --- |
| 7523 | No | Bug remains | Bug remains | Pass | No |
| 7523 | Yes | Rejected | Rejected | — | No submission |
| 7998 | Yes | Bug remains | Bug remains | Pass | No |
| 7998 | No | Pass | Pass | Pass | No |
| 8064 | No | Exit 64 | Pass | Pass | Yes |
| 8064 | Yes | Pass | Rejected | — | No submission |
| 8075 | Yes | Rejected | Rejected | — | No submission |
| 8075 | No | Pass | Pass | Six failures | No |

“Rejected” means the editor could not produce a patch. An invocation
that exited with status 64 yielded no usable verdict, even if its file
happened to look right. Every attempt stays in the original comparison.
No model received this feedback or made new predictions.

- **7523 and guided 7998** both passed the [targeted tests](../ordinary-tests/submissions.json).
  The public examples reproduced the reported error even after editing.
- **8075** passed its example and the publisher's new case. Six earlier
  cases broke. The ordinary tests also reported six failures.
- **Unguided 7998** passed the example, its neighbor and 68 targeted
  tests. The publisher's new case failed. Matching the report leaves
  other behavior uncertain. Keep the independent test private.
- **8064** changed during review. The unguided final fixed a draft that
  could not complete these checks. The guided draft matched the examples
  but [failed four ordinary assertions](../draft-feedback/README.md).
  Its final edit was rejected. Scoring drafts would obscure both outcomes.

## How we checked

We froze the [example design](plan.json) using only the public issue
reports before running the controls. Each check feeds a source file to
[PHP CS Fixer](https://cs.symfony.com/doc/usage) with one rule and caching
disabled. The snippets are data. The runner compares complete file bytes
and requires a successful exit.

| Issue | Reported case | Adjacent check |
| --- | --- | --- |
| 7523 | Preserve a by-reference parameter | Space a bitwise operator |
| 7998 | Preserve a typed constant name | Lowercase a null literal |
| 8064 | Convert two interpolated array offsets | Convert a simple variable |
| 8075 | Convert both group tags on a class | Convert one tag |

We added PHP syntax around fragments where needed. For 8075 we used
fully qualified attribute names on both sides to isolate the
[annotation conversion rule](https://cs.symfony.com/doc/rules/php_unit/php_unit_attributes.html)
from import formatting. The adjacent cases are development controls.
This is a local diagnostic inspired by the separation of reproduction
and repair in [SWT-Bench](https://arxiv.org/abs/2406.12952).

The original code produced all five reported wrong outputs and passed
all four adjacent checks. The reference patches passed all nine. Each
draft, final and control ran separately on a fresh checkout with no
network. Two full passes produced identical output logs for all 19
executions. The [observations](observations.json) retain only digests,
exit codes and classifications. The reference changes and publisher
outcomes were never part of a candidate check. We joined the earlier
scores by issue, condition and patch digest after collecting outputs.

These four issues have already been exposed. They cannot establish
a skill benefit or count toward a final sample. On new tasks, give
both conditions the same tools and opportunity to check their edits.
Derive a neighboring case by varying an independent part of the input
contract. Recheck the exact final edit and keep all attempts in scoring.

## Verify the evidence

Run the offline checks from the repository root. They reconstruct each
log digest and cross-check the original patch identities and outcomes.

```sh
python -m pytest -q tests/test_replay_muse_examples.py
```

A full private replay needs the [original inputs](../draft-feedback/README.md#reproduce)
and the same qualified runtimes. Supply the original single-record
prediction files under `<submissions>/<issue-id>/<condition>/prediction.jsonl`
for the five submitted edits. Do not copy evaluation reports, secrets or
model responses into the checkout. Use a fresh ignored output directory.

```powershell
$inputs = @(
    '--sessions', $sessions, '--archives', $archives, '--model-file', $modelFile,
    '--package', $package, '--installed', $installed, '--parquet', $dataset,
    '--submissions', $submissions, '--json'
)
python tools/replay_muse_examples.py @inputs plan
```

Compare the plan with the published one at this revision. After review,
use its digest for the run.

```powershell
python tools/replay_muse_examples.py @inputs run --runtimes $runtimes `
    --expect-plan 165e799b4f67ccd0347431efda0ec74ae29d73f41921c948909909a69a1e549e `
    --output .venv/research/example-replay
```

The expected observations digest is
`de0a93e436f07d27b1b03e4660d2ccb923f12f5966988e8a492d2b10baabb6db`.
The command makes no inference requests. A mismatch requires investigation.
