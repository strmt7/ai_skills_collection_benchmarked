# Windows launcher qualification

On 18 December 2026 the default 64-process development job failed during
skill loading. The client can use up to 120 processes. Windows applies
[enclosing job limits](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs)
to child jobs. The launcher now allows 124 processes for the two direct
prompt checks, below the engine limit of 128. Memory and time limits stay fixed.

To repeat the [controls](controls.json), use the same qualified client and
40-guide archive identified by digest in the results. Run
`./dev.ps1 python tools/qualify_package_activation.py --qualification <context> --archive <archive> --name fastapi-router-contracts --json`.
Repeat with `--order enabled-first` and the relative Windows script path.
Both orders passed for this one guide. The original failure alone does
not establish which native helper failed or the minimum sufficient limit.

Run `./dev.ps1 python tools/qualify_skill_inventory.py --qualification <context> --check-discovery --json`
separately. This host exposed 35 outside entries and correctly exited 3
before prompt capture. All four jobs reported zero remaining processes.
No model ran. Baseline isolation and comparative performance remain unproven.
