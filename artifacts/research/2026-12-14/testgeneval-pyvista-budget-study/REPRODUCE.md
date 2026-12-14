# PyVista output budget comparison

This block used Qwen3.5 9B on slots 19 to 24 of the [frozen 24-slot development frame](../testgeneval-marshmallow-qwen35/follow-on-development-frame.json).
Both output caps used the same project source and paired seed. The publisher's primary outcome is the test result before filtering.
Coverage comes from the filtered test run. [TestGenEval method](https://testgeneval.github.io/index.html)

The complete rendered prompts needed 7,733 to 8,566 tokens. The original 32,768-token context and both output caps fit every request. A native model observation confirmed the allocation. The score replay checks the engine's recorded prompt counts. [Context and source evidence](source-admission.json)

## Recorded outcomes

| Output cap | Guidance | Unfiltered test pass | Filtered coverage | Prompt tokens | Generated tokens | Finish |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 4,096 | No added guidance | Fail | 90.56% | 7,733 | 4,096 | Output limit |
| 4,096 | Karpathy | Fail | 88.84% | 8,319 | 4,096 | Output limit |
| 4,096 | Maintained property-testing | Fail | 89.27% | 8,566 | 4,096 | Output limit |
| 8,192 | No added guidance | Fail | 94.85% | 7,733 | 8,192 | Output limit |
| 8,192 | Karpathy | Fail | 90.13% | 8,319 | 8,192 | Output limit |
| 8,192 | Maintained property-testing | Fail | 94.85% | 8,566 | 8,192 | Output limit |

The pinned Linux testbed ran independent correct, incorrect and invalid-syntax controls.
On the same interpreter, an independent mutation fixture resumed 38 of 57 jobs and reproduced the uninterrupted outcome.
Full mutation scores and a signed-in Codex comparison remain pending.

## Frozen frame summary

The four development tasks recorded 24 attempted requests and 24 native scores. Each cell gives unfiltered passes over observed scores. Each task contributes one paired seed.

| Output cap | No guidance | Karpathy | Maintained property-testing |
| ---: | ---: | ---: | ---: |
| 4,096 | 0 / 4 | 0 / 4 | 0 / 4 |
| 8,192 | 0 / 4 | 0 / 4 | 0 / 4 |

[Previous pvlib results](../testgeneval-pvlib-budget-study/REPRODUCE.md) · [Previous pydicom results](../testgeneval-pydicom-budget-study/REPRODUCE.md) · [Astroid results](../testgeneval-astroid-budget-study/REPRODUCE.md)

## Replay

Obtain the three files named in [Publisher parser sources](publisher-parser-sources.json) at the recorded TestGenEval revision.
From this directory, run the replay with a supported collection Python interpreter.

    python -I replay-publisher-report.py --publisher /path/to/testgeneval

For an independent CPU token recount, add `--tokenizer /path/to/tokenizer.json` with the exact bytes identified in [Context and source evidence](source-admission.json).
This optional check uses the `tokenizers` package and verifies the tokenizer digest before decoding.

The replay checks every member of [the evidence archive](evidence.zip), compares model prompt counts, and recomputes the original publisher scores.
[Observations](observations.json) retains all frozen slots and links earlier results by digest.
[Cleanup](cleanup.json) records the final model and owned testbed state.
