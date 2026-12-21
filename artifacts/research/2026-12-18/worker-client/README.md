# Linux worker qualification for Codex 0.179.0

The package-free client listed no skills in four disposable workers. Each
installation worker started empty and returned to an empty inventory after
removal. The direct archive exposed 43 entries including mandatory tools.
The library archive exposed four. The [observations](controls.json) cover
offline discovery and scripted request construction only. No account, model
inference or task grading was involved.

## Why the first run failed

The first pair used the new executable with the previously reviewed request
profile. The checker rejected the tool definitions, as intended. A comparison
with the prior package-free request found two changes.

- Two output-budget descriptions changed from a default of 10,000 tokens to
  returning all captured output up to policy limits when omitted.
- Client metadata now contains the originator value `codex_exec`.

Applying just these edits to the [previously qualified profile](../../2026-12-16/worker-baseline/README.md)
reproduced the new instruction and settings digests. The workspace digest
remained identical. The first pair then passed offline replay. It is the
calibration pair, not a prospective confirmation. Three subsequent pairs
passed live and on replay with the updated fixed digests.

All four pairs rejected changes applied identically to both workers. The
controls restored the previous budget descriptions, removed the originator,
inserted developer guidance or inserted workspace context. These 16
perturbations reuse the captured requests. They are regression tests.

## Reproduce

Use the [worker commands](../../../../docs/native-benchmark-controller.md#compare-explicit-and-neutral-requests-in-the-disposable-worker)
and the scheduled archives and skills in the observations. Use fresh output
directories and run serially. The historical ZIPs predate the current
candidate. Do not equate an archived skill with its latest revision.
The controller checks the compressed archive and each selected executable
against fixed sizes and SHA-256 digests. For this qualification the archive
also matched the [published npm SHA-512](https://registry.npmjs.org/@openai%2fcodex/0.179.0-linux-x64).

Keep native requests private. Recheck earlier trials with their original
controller, checker, runtime and client. A mismatch after changing clients
requires independent review of the request differences before updating
any expectation. Windows sign-in isolation and model performance remain
separate requirements.
