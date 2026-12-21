# Scripted worker baseline

A package-free worker and an installation worker can receive the same unintended
instructions. Comparing the pair alone will miss that change. The Linux request
checker now compares the baseline against three reviewed SHA-256 values before
it accepts the experiment.

## What the controls showed

Four paired runs used the pinned 0.177.4 client, eight fresh containers and 64
distinct scripted sessions. Each package-free worker listed zero skills. Each
installation worker started empty, detected an outside control and three fixture
skills, reset to empty and discovered the same inventory twice. Removal returned
the count to zero. Direct installation exposed 40 guides and three required tools.
The library exposed one router and the same three tools.

The scheduled runs used the earlier checker. Offline replay with the revised
checker accepted all four unchanged pairs. In separate copies, the same change
was applied to every request in both workers. The four changes affected a
developer instruction, workspace context, tool description or request setting.
The earlier checker accepted all 16 altered pairs. The revised checker rejected
all 16. The four changes share captures and are regression controls, not
independent model trials.

The [records](controls.json) include the frozen order, archive hashes, native
transcript digests, both checker versions and per-case outcomes. Keep raw
requests and host-specific runtime records in private qualification storage.
No account, model inference, task score or signed-in comparison was involved.
The Windows client qualification remains separate.

## Reproduce and maintain

Run `python -m pytest -n 0 tests/test_worker_requests.py` for the synthetic
regressions. On the [qualified worker](../../../../docs/native-benchmark-controller.md),
use a new output directory for each entry in the recorded order.

```text
python tools/qualify_worker_discovery.py --archive ZIP --runtime RUNTIME --output NEW_DIRECTORY --request-skill NAME --json
python tools/qualify_worker_discovery.py --archive ZIP --check NEW_DIRECTORY --request-skill NAME --json
```

Recheck the original capture with its original checker. For a checker change,
replay the native bytes separately and compare all output fields except the
changed checker's own source digest. Never replace a recorded result.

The earlier direct and library controls used the same executable. Their first
requests provided matching profiles. The later package-free controls reproduced
them. The profile covers the instruction and tool prefix, the entire workspace
message and the normalized request settings. The existing session checks run
before discarding session-specific fields. Only the dated workspace field varies
between days. Replace one validated ISO calendar date with `DATE` for the profile
comparison only. The pair still has to agree on the actual date. The exact user
request is checked separately. Hash each component as compact UTF-8 JSON with
sorted keys, non-ASCII characters preserved and finite numbers only.

Requalify the profile for a new client or runtime. Inspect differences in
independently captured, package-free requests and confirm their origin before
changing a digest. A self-consistent run alone cannot authorize a new baseline.
