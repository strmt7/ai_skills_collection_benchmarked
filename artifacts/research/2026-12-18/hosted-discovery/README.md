# Windows discovery workflow checks

The [workflow](../../../../.github/workflows/windows-baseline.yml) checks
whether a fresh Windows worker can provide an empty skill inventory.
It makes no remote model request. The [local results](controls.json)
do not establish a GitHub-hosted result.

## Real client on a shared Windows host

The exact PowerShell step ran with a local checkout, a temporary cache
and Codex 0.179.0. All 31 anonymous context checks passed. Discovery
verified three temporary guides and found 35 outside entries. The step
failed as intended. No personal guides were removed or disabled.

The [pinned client](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/ext/skills/src/host_roots.rs#L151-L167)
uses both the configuration folder and the operating system user's
home directory. [Disabling skills](https://learn.chatgpt.com/docs/config-file/config-reference)
controls activation. It cannot demonstrate an empty inventory.

## Synthetic workflow tests

The [test](../../../../tests/test_windows_baseline.py) runs the workflow
step in a temporary directory with simulated command output. Only the
empty inventory with valid positive controls should pass. It checks
outside entries, mismatched and stale digests, missing fixtures,
unexpected inference, a malformed flag, contradictory counts and command
failure. The test also checks that a private marker stays out of the
summary and console.

A clean synthetic case tests the workflow logic. Only an actual hosted
run can establish the discovery result for that runner. Neither check
authorizes signed-in trials.
