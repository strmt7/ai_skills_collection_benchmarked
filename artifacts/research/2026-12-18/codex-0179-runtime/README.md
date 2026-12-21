# Windows CLI qualification

Codex 0.179.0 passed a fresh Windows x64 installation, reuse of the
same cache and all 31 model-free context checks. The installer used
a relocated checkout with a space and a combining character in its path.
It checked all 47 files and three public resources on both runs. The
temporary installation was removed after verification.

## Activation and resource use

Both versions passed all four cases. Each row used a fresh installation
and four scripted requests. Peak memory is for the Windows job containing
the checker and its children. The table shows MiB rounded to the nearest
whole number. The [controls](controls.json) include exact byte counts.

| Installed entrypoint | Mention | First request in pair | 0.177.4 peak MiB | 0.179.0 peak MiB |
| --- | --- | --- | ---: | ---: |
| `eval-harness-integrity` | Name | Disabled | 113 | 429 |
| `skill-library` | Name | Enabled | 82 | 85 |
| `skill-library` | Link | Disabled | 80 | 84 |
| `fastapi-router-contracts` | Link | Enabled | 110 | 428 |

The newer client used substantially more memory in the two direct
installations. Both stayed within the existing request job budget.
The library router used less memory in these checks. Run one installation
at a time on constrained workers. These are individual observations on a
shared host, with the newer version tested first. They cannot establish
a typical peak, latency improvement or universal resource requirement.

## Reproduce the comparison

1. Use the [Windows bootstrap](../../../../toolchains/bootstrap/README.md)
   for each client in a separate disposable directory. Record the client,
   catalog, controller and archive digests. Recheck the context qualification.
2. Follow the [activation procedure](../../../../docs/native-benchmark-controller.md#check-explicit-skill-activation-in-a-zip)
   with the same direct and library archives in the order shown. Use
   `--name` for the installed entrypoint, `--linked` for the two links
   and `--order enabled-first` where indicated. Run the jobs serially.
3. Require the exact installed wrapper, the unchanged disabled request,
   four distinct sessions and successful closing checks. Compare the
   package, wrapper, order and scope observations across clients. Retain
   the client and qualification digests separately for each run.

The [release](https://github.com/openai/codex/releases/tag/rust-v0.179.0)
and npm platform package were checked separately. The Windows pin
does not change the Linux scripted worker. Each run saw 35 outside user
skills. The library comparison verifies the router wrapper only.
[Explicit invocation](https://learn.chatgpt.com/docs/build-skills) does
not measure automatic selection. No model was called. A clean signed-in
worker, complete runner qualification and independent task scores remain
necessary before making an efficacy claim.
