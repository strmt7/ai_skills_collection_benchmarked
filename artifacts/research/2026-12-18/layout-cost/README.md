# Direct installation or library?

Use direct installation to call a few skills by name. A library keeps a
long list out of the first request, at the cost of a separate lookup.
In this experiment the smaller listing saved only 12 bytes for one skill.
Once project guidance was included, the direct layout used 215 fewer bytes.

The table shows extra UTF-8 bytes above a common 27,533-byte neutral
request. The last column subtracts the library from the direct layout,
including project guidance. Positive numbers favor the library.

| Skills | Direct listing | Library listing | Direct with project | Library with project | Bytes saved with project |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 612 | 600 | 772 | 987 | -215 |
| 4 | 829 | 600 | 989 | 987 | +2 |
| 8 | 1107 | 600 | 1267 | 987 | +280 |
| 48 | 3895 | 600 | 4055 | 987 | +3068 |

## Scope

Codex CLI 0.179.0 ran in 16 disposable Linux containers with scripted
responses. Each layout used a clean worker and a separate installation
worker. Three project tools were present in both layouts after installation.
The library listed one router alongside those tools. All measurements count
message text only. Tool declarations, envelopes and later file reads are
excluded. These observations cannot establish token cost, successful routing
or model quality. Four nested selections do not establish a universal cutoff.

## Reproduce the comparison

Run `python verify.py` from this directory to check the retained
[reports](reports.json) and table using the Python standard library.
This recalculates the differences. Regenerating requests requires the
[discovery workflow](../../../../docs/native-benchmark-controller.md#compare-explicit-and-neutral-requests-in-the-disposable-worker)
and the measured Git tree recorded in the experiment. A new tree or client
is a separate observation.

For each selection, pass its exact IDs as repeated `--skill` arguments.
The fixed target is `python-ordered-work`. Other entries join in ascending
SHA-256 order of the UTF-8 catalog ID. The 48 entries are the maintained
packages under `included/improved/skills/`. Two separate packaging repairs
were outside this export. The experiment alternates which layout runs first.

Use fresh output directories for each capture. Run the controller's offline
checks, then run `tools/report_worker_context.py` with the same selection,
both directories and `--request-skill python-ordered-work --json`.
Compare the signed savings fields, including `bytes_saved_with_project_by_library`
for the last column. Capture hashes identify the original requests and
will change across runs. Keep raw requests and machine paths private.
