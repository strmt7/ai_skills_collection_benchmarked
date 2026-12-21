# Testing one skill across different installations

Codex CLI 0.178.0 on Windows sometimes listed the requested FastAPI
entrypoint as enabled without adding it to the request. The same 633-byte
entrypoint reached the request in both one-guide checks. The results
do not establish a general limit on the number of installed guides.

## Observations

Each cell represents one fresh installation. A check passed when the
enabled request included exactly the installed wrapper and the disabled
request matched its startup control. In every omission, the enabled and
disabled requests contained the same seven messages with no matching
wrapper. The checker retained all omissions as failures.

| Selection A | Selection B | A disabled first | B enabled first | B disabled first | A enabled first |
| --- | --- | --- | --- | --- | --- |
| Early removal (39) | Late removal (39) | Omitted | Omitted | Omitted | Omitted |
| Full (40) | Single (1) | Omitted | Passed | Passed | Omitted |
| First (14) | Next (14) | Omitted | Passed | Passed | Passed |
| First + tail (27) | Next + tail (27) | Omitted | Passed | Passed | Passed |
| Next (14) | First (14) | Passed | Passed | Passed | Passed |
| Next + tail (27) | First + tail (27) | Passed | Passed | Omitted | Passed |

The last two rows are follow-ups with the archive sequence reversed.
They were scheduled after observing different outcomes in the earlier
14-guide checks. Keep them separate from the initial observations.
For the first 14-guide selection, the disabled-first check differed
between runs. For the first 27-guide selection, the wrapper was missing
in both disabled-first checks and present in both enabled-first checks.
Two observations per order are insufficient to establish causation.

## Reproduce the selections

Use the ordered `full_selection` in [controls.json](controls.json).
The target is `fastapi-router-contracts`, number 14 when counting from
one. Each group also includes the same three mandatory development tools,
excluded from the guide counts.

- Early removal excludes `api-design-current` from the full set.
  Late removal excludes `workflow-call-inputs`.
- First uses entries 1–14. Next uses entries 14–27. Their only shared
  guide is the target. For each 27-guide selection add entries 28–40.
- Single contains only the target. The full and single controls use
  the archives from the earlier mention study.

Build both maintained direct selections at one revision. After anonymous
context qualification, run the following command separately for each row.
In the recorded experiment the package input tree was
`99f4e0b06925d7952ce7b527a05fd4da67ae5cfd`. The two archive digests
and target digest were recorded before launching each series.

```powershell
./dev.ps1 python tools/qualify_package_activation.py --qualification $output `
  --archive $firstZip --compare-archive $secondZip `
  --name fastapi-router-contracts --json
```

Check the four attempts, their order, and the closing status. The command
returns a failure status for any omission. The outside inventory was
compared across the four installations within each invocation. It was
not pinned across independent invocations. This was a shared worker.
Additional differences include temporary paths, execution times and the
generated selection summary. Repeat on a clean worker before generalizing.

The [explicit mention](https://learn.chatgpt.com/docs/build-skills) was
fixed. A scripted responder observed the requests without model inference.
These controls cannot measure automatic selection or task performance.

## Verification after the parser correction

Python 3.11 accepted an explicit `--repeat 1` with `--compare-archive`
because the supplied count matched the parser default. The checker now
applies the default after parsing. The conflict test passed on Python
3.11 through 3.14. None of the six comparisons above supplied a count.

A separate run with the corrected checker repeated the 40 versus 1
comparison. In the same column order the results were omission, pass, pass, omission.
The fourth experiment in `controls.json` records this repeat separately.
Each experiment identifies the checker it used by SHA-256.
