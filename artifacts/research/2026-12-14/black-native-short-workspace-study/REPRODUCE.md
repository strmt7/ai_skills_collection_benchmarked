# Black comparison after Windows shell recovery

The official Codex CLI ran three serial Qwen3.5 9B attempts on the original
SWE-Skills-Bench Black task. Each used the same task, grader, model parameters,
time and storage limits, and a fresh 88-unit Windows workspace.
Guidance was the assigned difference between the arms. The reference
instructions match the pinned upstream Karpathy revision.
[Windows shell qualification](../windows-native-shell-paths/REPRODUCE.md)

| Guidance | Publisher cases passed | Outcome | Shell calls completed | Output tokens |
| --- | ---: | --- | ---: | ---: |
| No added guidance | 19/19 | Passed | 17/17 | 9274 |
| Maintained property-testing | Unscored | Timed out | 133/133 | Unavailable |
| Karpathy | Unscored | Timed out | 120/120 | Unavailable |

The original grader scored 1 of three planned arms. Incomplete arms retain their observed outcomes. The unguided baseline reached the accuracy ceiling. This task cannot establish an accuracy gain over it. CLI token and timing figures describe these runs. Cache and
resident model reuse limit cross-arm timing attribution. The archive retains
the original publisher results and the evidence needed to verify each score.
[Study observations](observations.json)

The benchmark used the recorded runtime snapshot. Its path admission implementation and source digests are retained with the outcomes. The final runner also preserves the original filesystem error when allocation fails in all candidate locations.
[Execution source digests](execution-sources.json) · [Recorded path implementation](trial-context.py.txt)

Replay the frozen results from the repository root.

```text
python artifacts/research/2026-12-14/black-native-short-workspace-study/replay.py
```
