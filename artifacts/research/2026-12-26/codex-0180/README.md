# Codex 0.180.0 installation and request checks

For a large Windows collection, use the library layout. For direct activation,
install the guides you need and check the resulting package. These observations
cover the [0.180.0 release](https://github.com/openai/codex/releases/tag/rust-v0.180.0)
and packages built from [058397e0](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/058397e097720372ea936a01887e651c5149c080).
All replies were scripted locally. No model was called.

## Windows x64

The [bootstrap](../../../../toolchains/bootstrap/README.md) installed the official
npm platform package in a relocated directory and reused it on a second run.
The 47 package files, license, notice and unmodified model catalog matched the
[pin](../../../../toolchains/bootstrap/codex.json). All 32 context checks passed.
The separate empty-discovery check found outside skills and stopped before the
first prompt. A clean signed-in baseline remains unqualified.

| Layout | Guides | Installed entries | Target | Name | File link |
| --- | ---: | ---: | --- | --- | --- |
| Direct | 126 | 129 | fastapi-router-contracts | Startup failed | Startup failed |
| Library | 126 | 4 | skill-library | Passed | Passed |
| Direct | 40 | 43 | fastapi-router-contracts | Passed | Passed |

The same direct wrapper bytes appear in both selections. The larger direct
installation hit the 120-process job limit while capturing the disabled
baseline. Selecting one name still leaves the entire installation visible
to the client. The failed controls produced no enabled/disabled comparison.
The library checks establish router activation only. Two selection sizes
cannot establish a general capacity threshold.

The first four checks produced the same outcomes before and after the
checker began identifying startup failures. The [Windows record](windows.json)
retains the final six runs in execution order. To repeat them, use the
[activation procedure](../../../../docs/native-benchmark-controller.md#check-explicit-skill-activation-in-a-zip)
with the given target. Run direct name, library name, library link and
direct link, then both mentions for the 40-guide direct installation.
Alternate disabled-first and enabled-first, starting with disabled-first.
Use fresh installations. For the smaller package use the IDs from the
[earlier comparison](../../2026-12-18/worker-client/controls.json) direct archive.
See [the exact selection](selection.json) for all three builds.

## Linux x64

The [discovery and request controls](controls.json) used four disposable
workers, two per layout, with 16 scripted requests per layout. Each clean
inventory was empty. After installation, two listings agreed. Removal
restored the empty inventory. The client matched the existing instruction,
workspace and settings digests without recalibration.

With project guidance, the direct listing added 9,490 bytes of UTF-8 message
text and the library added 982. For a separate known-name calculation,
activation plus prescribed reads for the Azure Pipelines generator totaled
10,094 bytes directly and 10,912 via the library. Those reads were modeled.
Neither measurement gives token usage, overall task cost or quality.

Repeat with the [worker procedure](../../../../docs/native-benchmark-controller.md#worker-profile-and-inputs)
using the direct and library ZIPs. Request `azure-pipelines-generator` and
`skill-library`, respectively. Compare the verified captures using
`report_worker_context.py --archives` with `--known-name`.

The CLI rejected `--web-search` before the subcommand. Placing it and
`--effort` after `exec` removed the deprecation warnings and preserved the
request controls. App-server uses configuration overrides. The command
worker reported four namespace warnings under the external container
boundary. Timeout and interruption checks found no remaining child processes.
The [shutdown captures](shutdown.json) cover controller exit and output
overflow. Both leases expired, and neither case admitted a submission.
These checks do not qualify a complete agent trial.
