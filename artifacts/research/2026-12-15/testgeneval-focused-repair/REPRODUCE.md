# Does a focused edit fix the first failure?

**No targeted recovery in 24 attempts.** Qwen3.5 9B produced 13 responses
that could be applied. Every resulting file failed. Four revisions broke a
previously passing test. Three repaired syntax in a truncated file, but all
41 resulting tests failed. The experimental guidance remains a research
candidate.

## Verify the evidence

Run this offline in the checkout with Python 3.11–3.14.

```sh
python -I -B artifacts/research/2026-12-15/testgeneval-focused-repair/replay.py
```

The [replay](replay.py) checks the [registration](study-registration.json),
[completion log](completion.json) and native archive against fixed digests.
It reconstructs each prompt, submitted file, input packet and observation,
then compares the results with [the published counts](observations.json).
It reads archived predictions as data and requires the parent studies in
the checkout. It needs no model, Docker installation or third-party packages.

## What changed

We used the same four unguided drafts as in the
[earlier revision study](../testgeneval-revision-feedback/REPRODUCE.md).
This time we asked for just the first failure to be addressed. We replaced
the final output instruction in each original prompt, supplied the raw draft
and the same bounded diagnostics, then crossed two output formats with three
instruction sets. This changes the task from the publisher's original study.
The [protocol](protocol.md) describes the comparisons.

| Format | Guidance | Applied | Lost a pass | Reached output limit | Input tokens | Output tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Full file | Ordinary | 2/4 | 1 | 2 | 78,331 | 12,619 |
| Full file | Karpathy-derived | 2/4 | 1 | 2 | 80,675 | 12,619 |
| Full file | Experimental | 2/4 | 1 | 2 | 79,347 | 12,619 |
| One replacement | Ordinary | 4/4 | 1 | 0 | 78,499 | 4,335 |
| One replacement | Karpathy-derived | 2/4 | 0 | 0 | 80,843 | 1,470 |
| One replacement | Experimental | 1/4 | 0 | 1 | 79,515 | 8,300 |

Each row totals four scheduled attempts, including invalid replies.
Applied means the response satisfied the format and produced a complete
file for execution. One accepted edit left the file unchanged. The six full
rewrites that reached the limit all lacked a closing fence. Five replacement
responses also violated the single-fence rule. We never extracted a more
favorable answer after seeing a failure. The [format](method.py) requires
one exact whole-line match and preserves surrounding bytes. It draws on
[Aider's edit formats](https://aider.chat/docs/more/edit-formats.html).
This study did not run Aider.

The three full-file arms returned identical files within each of the two
projects where they met the format requirement. The three accepted Astroid
edits also produced identical files. These are repeated observations from
four exposed projects. The seven paired comparisons each had four ties on
failure and zero missing pairs. Fewer output tokens can reflect rejected
responses. They cannot establish greater efficiency at successful repair.

## What the tests detected

For the three executable drafts, recovery required the originally failing
item to pass without losing identities, passing items or fixture integrity.
For Astroid, collection had to recover with at least one passing item.
These are separate from clean whole-file execution.

The [four independent faults](faults.json) change one behavior per project.
Each hand-written witness passed on the reference and failed by assertion on
the altered version. An unrelated test passed on both versions. None of the
models received the altered versions, the witnesses or their results.

| Project | Injected change | Draft detected it | Applied revisions | Revisions detecting it |
| --- | --- | --- | ---: | ---: |
| pvlib | Omit ambient temperature | Yes | 4 | 4 |
| pydicom | Reverse an ordered sequence | No | 4 | 0 |
| Astroid | Represent addition as subtraction | Unmeasured | 3 | 0 |
| PyVista | Reverse grid dimensions | No | 2 | 0 |

Only a passing call that failed on the same item after injection counted.
The original Astroid file failed collection. No Astroid revision had a passing
reference call, so there was no opportunity to demonstrate sensitivity.
All four pvlib revisions retained the original detection. No revision
demonstrated detection of a new fault. Node identity is a hash of the pytest
node ID. Matching identifiers do not prove that assertions stayed equivalent.

## Exploratory location check

After scoring, we compared the submitted lines with the original drafts.
None of the ten applicable revisions to runnable drafts changed a line
inside the function containing the first reported failure. The table gives
one-based line numbers in the original drafts.

| Project | Failure line | Enclosing function | Applicable revisions |
| --- | ---: | --- | ---: |
| pvlib | 87 | 77–87 | 4 |
| pydicom | 16 | 14–16 | 4 |
| PyVista | 15 | 11–17 | 2 |

To reproduce, use the matching `case-N/s2-b0` draft in the
[intact study](../testgeneval-intact-files/REPRODUCE.md), retaining the
leading blank line. Apply `method.materialize` to each accepted response.
Find the function containing the reported line with Python's AST. Compare
the original and submitted byte lines using `difflib.SequenceMatcher` with
`autojunk=False`. Ignore equal spans. All changed spans were outside the
listed functions, including an import edit that could affect many tests.
One submission had no changes. The three Astroid replacements closed a
truncated expression at line 547, where no complete AST existed before
repair. This analysis was outside the frozen score. A shared fixture or
import can be the right place for a fix. We do not grade edit location.

## Execution and limits

The controller ran a fixed local Q4_K_M model serially through Ollama using
one seed per task, a rotated order, a maximum of 4,096 generated tokens,
240 seconds per request and no tools. The [candidate](candidate.md) was
frozen before generation. The registration is a local record without an
external timestamp. The 45 [protocol checks](controls.py) cover literal edit
application, malformed replies, incomplete rosters and fault transitions.

The 69 fresh container executions comprise 36 controls, seven original draft
runs and 26 revision runs. [The runner](inside.py) applied the publisher's
project patch, checked Git blob identities and verified the expected source
and test bytes after execution. Each injected change ran in a separate
testbed. The observer shares the test process and is intended for these
development diagnostics. The archive retains plans, admissions, transport
checks, model replies, process outcomes and native streams. Offline replay
cannot independently attest the original host or run order.

This is a noncommercial study using [TestGenEval](https://github.com/facebookresearch/testgeneval).
The [earlier studies](../testgeneval-intact-files/REPRODUCE.md) retain the
original model and project provenance. This evidence confers no distribution
rights for third-party inputs or model outputs.
