# pvlib output budget comparison

This study ran the first six conditions of a [frozen 24-slot frame](../testgeneval-marshmallow-qwen35/follow-on-development-frame.json)
on one published TestGenEval Lite development task with Qwen3.5 9B. Both budgets used the same
task, model settings and seed. Within each budget, only the added guidance changed.

The original TestGenEval Lite project patch applied to the dataset base reproduces the visible
source byte for byte. The same check passed for all four repositories in the frozen frame.
The study retrieved the publisher's project patch and prompt columns and left the reference tests
outside the controller and model inputs. [Source admission](source-admission.json)

## Recorded outcomes

| Output cap | Guidance | Unfiltered test pass | Filtered coverage | Generated tokens | Finish |
| ---: | --- | --- | ---: | ---: | --- |
| 4,096 | No added guidance | Fail | 29.35% | 2,603 | Stop |
| 4,096 | Karpathy | Fail | 90.22% | 4,096 | Output limit |
| 4,096 | Maintained property-testing | Fail | 93.48% | 4,096 | Output limit |
| 8,192 | No added guidance | Fail | 29.35% | 2,603 | Stop |
| 8,192 | Karpathy | Fail | 90.22% | 8,192 | Output limit |
| 8,192 | Maintained property-testing | Fail | 93.48% | 8,192 | Output limit |

The primary outcome is the publisher's test result before filtering. The coverage column comes
from the publisher's filtered test run. The two budgets each contain one attempt per guidance
condition. This is a descriptive result from one task and seed.

The native mutation control enumerated 2,191 jobs. The controller interrupted it after 173 results
because the measured throughput exceeded the allotted runtime. A second independent control
validated the publisher's supported acceptance and coverage mode before any model request.
The two controls agreed on the positive case's coverage. Full mutation scores and the other 18
scheduled model attempts remain pending.

The older Marshmallow study used the same evaluated code bytes as the original dataset patch.
Its reconstructed tree also included the merged changelog. The earlier metrics have not been
regraded on the exact dataset patch. [Source admission](source-admission.json)

## Replay

Obtain the three files named in [Publisher parser sources](publisher-parser-sources.json) at the
recorded TestGenEval revision. From this directory, run the replay with a supported collection
Python interpreter.

    python -I replay-publisher-report.py --publisher /path/to/testgeneval

The replay checks every member of [the evidence archive](evidence.zip) before parsing the native
logs. [Observations](observations.json) preserves all 24 slot identities, measured acceptance and
coverage, missing mutation scores and per-attempt model telemetry. [Cleanup](cleanup.json)
records the owned testbed and model state at the end of collection.
