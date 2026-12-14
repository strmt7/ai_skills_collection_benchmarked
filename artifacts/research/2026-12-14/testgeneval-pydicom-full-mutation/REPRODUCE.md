# TestGenEval Lite native pydicom mutation

The same public pydicom task, saved Qwen3.5 9B predictions, seed, and 4,096-token
output cap were used for all three conditions. Each archived session completes
all 831 jobs. The publisher filters tests that fail before running mutation.
All three original predictions failed unfiltered acceptance.

| Guidance | Frame slot | Filtered coverage | Filtered mutation score | Surviving mutants | Unfiltered acceptance |
| --- | ---: | ---: | ---: | ---: | --- |
| No added guidance | 8 | 72.17% | 21.78% | 650/831 | Failed |
| Karpathy | 6 | 71.18% | 25.51% | 619/831 | Failed |
| Maintained property-testing | 7 | 78.82% | 40.07% | 498/831 | Failed |

The 8,192-token slots produced the same raw prediction bytes for each condition.
They received no new mutation score in this checkpoint. The frame now has three
scored mutation slots and 21 unscored slots. One task and one seed give a
development comparison. Model efficacy and signed-in Codex performance remain
unmeasured here. [Frozen output-budget frame](../testgeneval-marshmallow-qwen35/follow-on-development-frame.json)
· [Original pydicom acceptance and coverage](../testgeneval-pydicom-budget-study/REPRODUCE.md)

The publisher generated each filtered test file, mutation configuration, and
job roster in the pinned Linux amd64 testbed. A fresh lease resumed the SQLite
checkpoint with Cosmic Ray 8.3.15. The score is 100 minus the native survival
rate. Cosmic Ray counts every completed outcome other than SURVIVED as killed.
The observations retain the worker and test outcomes. The reported uncertainty
is Cosmic Ray's completion estimate for this roster. Statistical uncertainty
across tasks, seeds, or models requires a broader study.
[Cosmic Ray commands](https://cosmic-ray.readthedocs.io/en/stable/reference/commands.html)

Every one of the 24 earlier frozen slots has a FAILED line from pytest
during the original publisher's per-test checks. Across those slots, the
pre-filter logs record 1,076 subprocess exits with code 0, 448 with code 1,
nine with code 2, and one with code 137. The cause of the last exit is
unresolved. Counts include repeated predictions across output budgets.
The next paired study should qualify a native harness that can inspect the
actual repository and run focused tests before submission.
[Run records and provenance](observations.json)

## Replay the evidence

From the repository root, use a supported Python runtime.

~~~text
python tools/replay_native_mutation.py artifacts/research/2026-12-14/testgeneval-pydicom-full-mutation/slot-06-evidence.zip
python tools/replay_native_mutation.py artifacts/research/2026-12-14/testgeneval-pydicom-full-mutation/slot-07-evidence.zip
python tools/replay_native_mutation.py artifacts/research/2026-12-14/testgeneval-pydicom-full-mutation/slot-08-evidence.zip
~~~

The replay uses the Python standard library. It verifies the recorded inputs,
launcher sources, stage transcripts and cleanup, then compares every mutation
specification and earlier result across checkpoints. It recomputes the score
from the full job roster and checks the native report. The archives include the
filtered tests, mutation configuration, SQLite snapshots and grader output.
[Evidence inventory](review.json)
