# Astroid output budget comparison

This block used Qwen3.5 9B on slots 13 to 18 of the [frozen 24-slot development frame](../testgeneval-marshmallow-qwen35/follow-on-development-frame.json).
Both output caps used the same project source and paired seed. The publisher's primary outcome is the test result before filtering.
Coverage comes from the filtered test run. [TestGenEval method](https://testgeneval.github.io/index.html)

All six planned 32,768-token requests exceeded the context limit in a CPU-only check. The complete rendered prompts needed 41,819 to 42,652 tokens. The controller retained the unlaunched requests and verified a 53,248-token context before the first model call. The same context limit applied to every guidance condition and both output caps. The request comparison checks that the original prompts, seed, output caps and model settings were preserved. Independent token counts matched the engine on 12 preceding requests. [Context and source evidence](source-admission.json)

## Recorded outcomes

| Output cap | Guidance | Unfiltered test pass | Filtered coverage | Prompt tokens | Generated tokens | Finish |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 4,096 | No added guidance | Fail | Unavailable | 41,819 | 4,096 | Output limit |
| 4,096 | Karpathy | Fail | 56.46% | 42,405 | 4,096 | Output limit |
| 4,096 | Maintained property-testing | Fail | 55.93% | 42,652 | 4,096 | Output limit |
| 8,192 | No added guidance | Fail | Unavailable | 41,819 | 8,192 | Output limit |
| 8,192 | Karpathy | Fail | 65.17% | 42,405 | 8,192 | Output limit |
| 8,192 | Maintained property-testing | Fail | 63.21% | 42,652 | 8,192 | Output limit |

The pinned Linux testbed ran independent correct, incorrect and invalid-syntax controls.
On the same interpreter, an independent mutation fixture resumed 37 of 57 jobs and reproduced the uninterrupted outcome.
Full mutation scores and a signed-in Codex comparison remain pending.

## Replay

Obtain the three files named in [Publisher parser sources](publisher-parser-sources.json) at the recorded TestGenEval revision.
From this directory, run the replay with a supported collection Python interpreter.

    python -I replay-publisher-report.py --publisher /path/to/testgeneval

For an independent CPU token recount, add `--tokenizer /path/to/tokenizer.json` with the exact bytes identified in [Context and source evidence](source-admission.json).
This optional check uses the `tokenizers` package and verifies the tokenizer digest before decoding.

The replay checks every member of [the evidence archive](evidence.zip), compares model prompt counts, and recomputes the original publisher scores.
[Observations](observations.json) retains all frozen slots and links earlier results by digest.
[Cleanup](cleanup.json) records the final model and owned testbed state.
