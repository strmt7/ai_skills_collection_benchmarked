# Why a listed skill can be missing from a request

On this Windows worker, a successful inventory lookup did not prove that
the separate Codex CLI 0.178.0 request process could load the same files.
The old 32-process job limit interfered with discovery. Do not treat
earlier omissions as evidence of a maximum installation size or poor
guide quality.

## What changed

The anonymous prompt check now monitors process-limit notifications and
allows 120 processes. It rejects a reported load failure even when the
client returns success. The 2 GiB job memory limit, 40 second timeout
and 8 MiB output limit are unchanged. This allowance does not apply to
ordinary context checks, the inventory RPC or model trials.

## Reproduction and results

Use the [paired installation procedure](../paired-installations/README.md)
with the 40-guide package as A and the one-guide package as B. Keep
`fastapi-router-contracts` and the explicit name mention fixed. The
installation order was A, B, B, A. Each completed installation used two
startup controls and one enabled and one disabled request. The order of
the latter two requests alternated. See [the recorded runs](controls.json).

| Run | Inner / outer process limits | Outcome |
| --- | --- | --- |
| final | 32 / 96 | Both A checks omitted the wrapper. Both B checks passed. |
| detail | 32 / 96 | Same outcome. Each A capture logged a load failure for the requested guide. |
| cap32 | 32 / 96 | Windows reported the active process limit on the first startup control. |
| cap80 | 80 / 96 | Windows again reported the active process limit before comparison. |
| cap120 | 120 / 128 | All four installations passed. No load error or limit signal in 16 captures. |
| ready | 120 / 128 | All four installations passed with the revised checker. |

The first two runs used temporary diagnostic counters. In the second,
every A capture also recorded [Windows error 1816](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--1700-3999-) (insufficient quota) among its skill load
errors. This count covers all skills. It cannot identify the error code
for an individual file. The monitored runs stopped on a limit signal,
so the two stopped runs provide no activation score. Peak job memory
across the 16 instrumented captures at 120 was 411,254,784 bytes.
Each monitored job reported zero remaining processes after cleanup.

The [client loader](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/ext/skills/src/loader/host.rs#L278-L305)
buffers concurrent reads. The [session startup code](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/core/src/session/session.rs#L1779-L1785)
logs individual load failures. Diagnostic wording may change between
client versions. Continue to verify the exact request and closing inventory.

The worker had outside skills. Temporary paths, scheduling and the
enclosing job limit varied. The experiment establishes that the lower
limits were reached. It does not establish a minimum viable limit, rule
out other causes, or qualify another worker. A local scripted responder
handled all requests. No model was scored.
