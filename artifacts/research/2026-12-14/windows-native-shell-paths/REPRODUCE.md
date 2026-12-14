# Windows benchmark shell paths

Deep Windows temporary paths stalled basic shell commands in the pinned Codex
CLI. All three arms of the previous development comparison used 240-unit
workspace paths and recorded stalled shell calls. A shorter owned workspace
restored shell operation in the scripted control.

| Workspace path (UTF-16 units) | Tool calls | Native exits |
| ---: | ---: | ---: |
| 90 | 8 | 7 |
| 170 | 8 | 7 |
| 190 | 1 | 0 |
| 201 | 1 | 0 |
| 205 | 8 | 0 |
| 240 | 8 | 0 |
| 60 (after a 240-unit request) | 8 | 7 |

The eight-call sequence includes a yielded shell session and its poll,
ordinary PowerShell errors, dependency access, and a pseudo-terminal command.
The deepest negative controls retained a running session even on the poll. The final
recovery control allowed an eight-second poll to observe clean shell exit.
These observations qualify a 228-unit private profile budget, including the
terminating null, for this launcher. The runner resolves the default Windows
Local AppData when the configured root cannot meet the budget. The repaired
run measured storage at the selected location and stopped all owned processes.
[Recorded controls](observations.json) ·
[Windows known-folder flags](https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/ne-shlobj_core-known_folder_flag)

The final qualification passed 21 context checks and all 11 formal Black
controls. The public entrypoint replay passed all 19 original publisher cases
on the reference edit. The unchanged and altered submissions passed 0 and 11
cases respectively.

One instrumented Qwen3.5 9B run in a 65-unit workspace completed 34 shell calls
and passed 19 publisher cases. That diagnostic used only the default condition
and contributes no comparative score.
[Earlier matched comparison](../windows-agent-process-limit/REPRODUCE.md)

Replay the retained shell output and qualification summary from the repository
root. The published pseudo-terminal traces omit the console title and retain
the original output digests.

```text
python artifacts/research/2026-12-14/windows-native-shell-paths/replay.py
```

On Windows, run the launcher, path and controller tests with the managed
runtime.

```powershell
.\dev.ps1 python -m pytest -q -n 0 tests/test_trial_context.py tests/test_qualify_trial_context.py tests/test_native_trial_runner.py
```

[Native runner guide](../../../../docs/native-benchmark-controller.md)
