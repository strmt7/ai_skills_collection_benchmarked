# Marshmallow development comparison

This study used one public TestGenEval Lite development task and one matched
seed with Qwen3.5 9B on a local Ollama server. The three conditions share the
publisher's full-generation prompt and scoring rules. The two interventions
add the pinned Karpathy guidance or the maintained property-testing skill.

The setup reconstructed the two non-test blobs from the published change.
Both match the merged Git tree. The original evaluator writes generated tests
at the sole changed test path before running them. The controller fetched
only the metadata and prompt columns required for this study.

[Trial plan](trial-plan.json) records the model, task, input hashes, settings,
and order. [Results](pilot-results.json) preserves the raw publisher outcome
fields, incomplete measurements, and token observations for every condition.
[Source admission](source-admission.json) records the dataset and source
identities. [Trial admission](trial-admission.json) records the independent
calibration, original grader version and installed evaluator packages.
[Controller archive](recorded-controller.zip) preserves the scripts and original metadata bytes used in
the measured workspaces.

To verify recorded scores, obtain the three source files in
[publisher-parser-sources.json](publisher-parser-sources.json) at the named
TestGenEval revision. From this directory, run the replay with a supported
collection Python interpreter.

```text
python -I replay-publisher-report.py --publisher /path/to/testgeneval
```

The replay checks publisher and native log digests before recomputing each
score. Every recorded response reached the 4,096-token output budget. The recorded comparison measures one development case and supplies
local calibration for later studies with independent tasks, seeds, and model
families.

## Observed outcomes

| Guidance | Unfiltered test pass | Coverage | Mutation score | Prompt tokens |
| --- | --- | ---: | ---: | ---: |
| None | Fail | 69.63% | 35.32% | 9,169 |
| Karpathy | Fail | 58.27% | 21.19% | 9,755 |
| Maintained property-testing | Fail | 68.40% | 30.48% | 10,002 |

Every condition used the same output budget and mutation roster. [The frozen follow-on frame](follow-on-development-frame.json) crosses two output budgets on four different development repository families.
