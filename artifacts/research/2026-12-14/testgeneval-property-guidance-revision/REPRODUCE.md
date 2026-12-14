# Property-testing guidance on four TestGenEval tasks

This public development study used the original TestGenEval full-generation prompt and native acceptance and coverage lane.
The four tasks and one seed per task came from the existing frozen development frame. Each task ran the four conditions serially in a balanced order.
The experiment compares instruction text on the same local Qwen3.5 9B model and 4,096 generated-token cap for each matched task.
The revised skill used 302 fewer input tokens per task than the current skill. Exact source, order, model, input and native output bindings are recorded in the manifest.

| Guidance | Unfiltered accepted | Unfiltered failed | Missing native result |
| --- | ---: | ---: | ---: |
| Unguided | 0 of 4 | 4 | 0 |
| Karpathy | 0 of 4 | 4 | 0 |
| Current property-testing | 0 of 4 | 4 | 0 |
| Revised property-testing | 0 of 4 | 4 | 0 |

The initial Astroid Karpathy grader expired during a delayed lease renewal. The native evaluator regraded the same saved prediction after a live watchdog qualification.
[Grader recovery evidence](astroid-grader-recovery.json)

Each attempt retains native compilation, filtered acceptance and coverage, and the model token observations.
Claims are limited to these four development tasks, this stateless model route, and the original acceptance and coverage lane. Mutation remains unmeasured for this study.

The replay uses the pinned TestGenEval checkout and original request archives already recorded in the four preceding studies. It reconstructs the revised request from the frozen instruction bytes and verifies every request digest, native response and publisher grade. This package retains generated responses and grader logs. The publisher prompt remains under its original terms.

```sh
python artifacts/research/2026-12-14/testgeneval-property-guidance-revision/replay.py --publisher <testgeneval-checkout>
```

[Publisher source](https://github.com/facebookresearch/testgeneval/tree/67ea3ff37643b3078413d6e4fadaae00ce8d9e5d)
[Study manifest](manifest.json) · [Attempt results](observations.json) · [Experimental skill](experimental-skill.md)

The SWT-Bench Lite development frame contains five prior TestGenEval issues at the same base commits. The five SQLFluff rows form one separate repository cluster. [Metadata-only scope check](swt-lite-development-overlap.json)

[Publisher license](https://github.com/facebookresearch/testgeneval/blob/67ea3ff37643b3078413d6e4fadaae00ce8d9e5d/LICENSE)
