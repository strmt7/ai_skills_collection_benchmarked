# Native Codex user-scope skill controls

Codex 0.177.4 loaded a synthetic user-scope skill from an owned private
`CODEX_HOME/skills` directory under the same options used by the benchmark
runner. The first request to the loopback fixture contained its body. With the
exact path disabled, the normalized request matched the request from before
installation. The same probe passed with its scratch path relocated under a
directory containing a space, an ampersand, and a Unicode character. No model
was invoked. [Machine-readable evidence](review.json)

## Replay the request qualification

Use the admitted Windows x64 Codex 0.177.4 executable and the explicit Python
and Git paths from the controller setup. Define `$codex`, `$python`, and `$git`
as those absolute executable paths. Use a fresh directory within this checkout's
private `.venv` for `$output`.
[Native controller setup](../../../../docs/native-benchmark-controller.md)

```powershell
$roots = @('--readable-root', (Split-Path -Parent $codex),
           '--readable-root', (Split-Path -Parent $python))
& $python -B tools/qualify_trial_context.py --cli $codex --python $python --git $git @roots --output $output
& $python -B tools/qualify_trial_context.py --check --output $output --json
```

The version 3 qualifier records an empty profile request, a request with an
owned user-scope skill, and a request with that skill's exact path disabled. It
also verifies the preserved project skill, matched comparison, shell, and
cleanup controls. The 11 anonymous Black boundary cases were revalidated with
the new context receipts.

## Inspect discovery separately

The model-free app-server probe used `initialize`, `initialized`, and
`skills/list` against a private Windows workspace. One generated skill was in
the user profile and one was in the project. Enabling or disabling
`features.skip_host_skill_discovery` left both entries enabled. Disabling an
unrelated path left both available too. Disabling the matching path produced
a disabled user entry, preserved the project entry, and excluded the user
body from a separate native `exec` request. The 35 other enabled user entries
observed on that host stayed enabled in each control. Counts can vary by host.
[App-server RPC](https://learn.chatgpt.com/docs/app-server)
· [Skill settings](https://learn.chatgpt.com/docs/build-skills)

In the pinned implementation, the user layer still exists when its contents
are ignored. The host skill root resolver associates user directories with
that layer. The snapshot flag is conditional.
[User layer](https://github.com/openai/codex/blob/50c90d2e9294930c2a5ee77eb106498f1e2a096e/codex-rs/config/src/loader/mod.rs#L592)
· [Skill roots](https://github.com/openai/codex/blob/50c90d2e9294930c2a5ee77eb106498f1e2a096e/codex-rs/ext/skills/src/host_roots.rs#L129)
· [Flag definition](https://github.com/openai/codex/blob/50c90d2e9294930c2a5ee77eb106498f1e2a096e/codex-rs/features/src/lib.rs#L376)

Counted comparisons require a clean discovery result and matched native
requests under the chosen official sign-in route. This qualification leaves
that requirement open. Raw host inventories and native requests stay outside
the published artifacts.
