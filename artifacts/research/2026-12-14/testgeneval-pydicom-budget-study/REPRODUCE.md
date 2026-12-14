# pydicom output budget comparison

This study ran slots 7 to 12 of the [frozen 24-slot frame](../testgeneval-marshmallow-qwen35/follow-on-development-frame.json)
on a published TestGenEval Lite development task with Qwen3.5 9B. Both budgets used the same
task, model settings and seed. Within each budget, only the added guidance changed.
The [pvlib block](../testgeneval-pvlib-budget-study/REPRODUCE.md) precedes this one.

## Recorded outcomes

| Output cap | Guidance | Unfiltered test pass | Filtered coverage | Generated tokens | Finish |
| ---: | --- | --- | ---: | ---: | --- |
| 4,096 | No added guidance | Fail | 72.17% | 1,818 | Stop |
| 4,096 | Karpathy | Fail | 71.18% | 3,638 | Stop |
| 4,096 | Maintained property-testing | Fail | 78.82% | 2,981 | Stop |
| 8,192 | No added guidance | Fail | 72.17% | 1,818 | Stop |
| 8,192 | Karpathy | Fail | 71.18% | 3,638 | Stop |
| 8,192 | Maintained property-testing | Fail | 78.82% | 2,981 | Stop |

The primary outcome is the publisher's test result before filtering. The coverage column comes
from the publisher's filtered test run. Each budget contains one attempt per guidance condition.
Full mutation scores and the last 12 scheduled attempts remain pending.

## Native evaluator controls

The original project patch reproduces the visible pydicom source byte for byte. The original
evaluator and its parser ran in the publisher's Python 3.8 testbed with 35 verified distributions.
The controller used project patches and prompt columns and kept publisher reference tests outside
the model inputs. [Source admission](source-admission.json)

An independent Linux control resumed 37 of 57 jobs after an
owned timeout. Its job outcomes and mutation rate matched an uninterrupted run.

A separate control captured a checkpoint from the original publisher mutation command on the real
pydicom task with an independent test. A fresh lease restored the exact patched code, filtered tests
and mutation configuration. The second checkpoint retained the original 3
results and reached 6 of 831 jobs. Neither checkpoint
is a complete mutation score. [Cosmic Ray commands](https://cosmic-ray.readthedocs.io/en/stable/reference/commands.html)

## Replay

Obtain the three files named in [Publisher parser sources](publisher-parser-sources.json) at the
recorded TestGenEval revision. From this directory, run the replay with a supported collection
Python interpreter.

    python -I replay-publisher-report.py --publisher /path/to/testgeneval

The replay checks every member of [the evidence archive](evidence.zip), recomputes the six native
acceptance and coverage results, and verifies that the two mutation checkpoints contain the same
job roster and unchanged earlier outcomes. [Observations](observations.json) preserves the
frozen slots and per-attempt model telemetry. [Cleanup](cleanup.json) records the owned testbed
and model state at the end of collection.
