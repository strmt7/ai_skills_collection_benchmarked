# Does an excerpt help repair a generated test?

On four previously seen TestGenEval Lite development tasks, neither condition repaired a first failure. Qwen3.5 9B produced two more applicable edits with the excerpt. One prevented the entire pydicom file from collecting. We have no evidence for adopting this prompt or promoting the experimental guidance.

| Measure | Numeric diagnostics | Same diagnostics plus a draft excerpt |
| --- | ---: | ---: |
| Scheduled and completed requests | 12 | 12 |
| Invalid edits | 5 | 3 |
| Applicable edits | 7 | 9 |
| Unchanged files among applicable edits | 1 | 2 |
| Files that failed collection | 0 | 1 |
| Files that ran and failed | 7 | 8 |
| Files that met the repair criteria | 0 | 0 |
| New fault detections demonstrated | 0 | 0 |
| Input tokens | 238,857 | 239,559 |
| Generated tokens | 14,105 | 13,600 |

## What went wrong

- **pvlib**. Three applicable edits changed the same unrelated assertion. They retained the original fault detection.
- **pydicom**. The unguided numeric edit broke one previous pass. The Karpathy-derived excerpt edit added an incomplete function definition. Its collection error left all 35 prior passes unexecuted. Those are not 35 observed assertion failures.
- **Astroid**. Six edits restored collection. All 41 calls failed on each revision.
- **PyVista**. Three edits left the file unchanged. One changed an unrelated assertion. Another added only a comment in the target function.

Edit locations are post-run observations. Scoring used execution outcomes. Invalid replies count as failed attempts. All requests completed. These results concern one local quantized model and a single seed per project. The 12 pairs reuse four drafts. This is a separate revision experiment outside the publisher's scoring protocol. It does not evaluate GPT or establish a reliable ranking of models or skills.

## Verify the evidence

Run this command from the checkout root with Python 3.11–3.14.

```sh
python -I -B artifacts/research/2026-12-15/testgeneval-diagnostic-comparison/verify.py
```

The [replay](verify.py) checks the registration, all 24 original requests and replies, earlier numeric requests, native test results, item transitions, fault controls, cleanup and summary. The replay uses the Python standard library and reuses the [frozen method](../testgeneval-focused-repair/method.py) and [fault definitions](../testgeneval-focused-repair/faults.json). It never executes a prediction or starts a model or container. Keep `trial.zip` closed. It includes untrusted model responses. The earlier study’s `inside.py` and this study’s `observer.py` are evidence from isolated workers.

Read [the protocol](protocol.md) for the frozen selection, conditions and recovery definition. N and L identify the two diagnostic conditions. Within each, 0 denotes unguided, K the community Karpathy baseline and R the experimental instructions in [the earlier study](../testgeneval-focused-repair/candidate.md). [observations.json](observations.json) contains individual results and pairings. [study-registration.json](study-registration.json) binds the schedule and model digest.

The new fault comparison independently reproduces the frozen method’s item IDs on every measurable pair. A reference collection error leaves fault detection unmeasured. Three pvlib revisions retained the draft’s detection. This check covers one seeded fault per project. It cannot establish general defect detection.
