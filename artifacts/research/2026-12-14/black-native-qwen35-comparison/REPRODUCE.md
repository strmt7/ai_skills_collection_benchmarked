# Black native coding comparison

The official Codex CLI 0.177.4 ran Qwen3.5 9B through local Ollama on one
public SWE-Skills-Bench development task. Each condition received the same
Black checkout, publisher prompt, tool permissions, seed, 32,768-token
context and 480-second time limit. The Karpathy and maintained-skill
conditions added their unchanged instruction files.
[Publisher benchmark](https://github.com/ControllableModel/SWE-Skills-Bench) · [Study record](observations.json)

| Guidance | Publisher cases passed | Publisher verdict | Quota launch failures | Output tokens | Agent elapsed seconds |
| --- | ---: | --- | ---: | ---: | ---: |
| No added guidance | 1/19 | Failed | 6 | 18,877 | 417.7 |
| Karpathy | Unscored | Incomplete | 14 | Unavailable | 480.1 |
| Maintained property-testing | 0/19 | Failed | 9 | 7,766 | 267.9 |

The original grader requires all 19 cases to pass. Windows reported
error 1816 during tool launches in every condition. The two completed
grader scores describe the outputs produced during that failure. The
Karpathy condition reached the time limit and remains unscored. This
comparison is inconclusive about skill efficacy. Token totals come from
the CLI, and elapsed time includes the effects of tool launch failures.
Microsoft records 1816 as a quota error. Which resource triggered it remains
unresolved. After model unload, a scripted provider completed 24 of 24 shell
calls through the same CLI boundary with zero quota failures. That control
used no model inference and supports only its observed conditions.
[Microsoft Win32 error codes](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--1700-3999-)
[Native controller and admission policy](../../../../docs/native-benchmark-controller.md)

## Windows shell diagnosis

In a scripted run with a four-process Windows job limit, the first shell
call yielded while it was still running. Starting the next shell produced
error 1816 and one native active-process-limit notification. Polling the
first session to completion restored shell access at the same limit.
The foreground control at four and the yielded control at 32 completed
without quota errors. Each control ended with zero owned processes.

The historical trials did not capture Windows job notifications. Their
traces show unfinished shell calls and identify the first reported quota
failure. The controlled result identifies a reproducible cause and
defines the next runner qualification. It cannot attribute the original
failures to a specific quota.
[Windows job limits](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information) ·
[Windows job notifications](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_associate_completion_port)

## Recheck the scores

From the repository root, run the replay with a supported Python runtime.

~~~text
python artifacts/research/2026-12-14/black-native-qwen35-comparison/replay.py
~~~

Replay verifies the archive and inventory digests, then reconciles the
publisher verdict, native pytest console, JUnit report, and reconstructed
submission manifest for every scored condition. The archive retains the
original native scoring records and selected portable process fields.
Digests bind those summaries to the private
original process records.

The runner repeated the model-free Black controls and passed the original
19-case verifier at its qualified public entrypoint. A separate live model
turn read a fresh fixture through the native shell and returned its nonce.
Three earlier process launches stopped before model inference because the
private Python launcher lacked the collection import path. Their frozen
plans were preserved for the actual comparison. Both live transport controls
are recorded separately from the benchmark attempts. The temporary model
alias was removed after the trials.
[Evidence inventory](review.json)
