# Draw publisher tasks before inference

Use [draw_muse_sample.py](../../../../tools/draw_muse_sample.py) to freeze
a sample and check every draft against it. The earlier inventory can tell
whether a proposed task is eligible. A draw also detects replacing it
with a different eligible task.

## 1. Review the population

Prepare the [pinned inputs](../../2026-12-28/publisher-population/README.md#repeat-the-count).
Use the same PowerShell `$inputs` array and a private directory outside the
checkout. Run the following command before choosing any tasks.

```powershell
python tools/draw_muse_sample.py @inputs --json
```

All six sources are required, even for one suite. The tool removes
development IDs and known content copies across suites, then sets aside
every repeated prompt, every [linked prompt](../../2026-12-28/publisher-overlap/README.md)
and every prompt too short for that screen. It does this before applying
quotas. In the [rehearsal](controls.json) that left 3,936 of 4,292 rows.

Review usage rights, other exposures, translations and shared problems.
To exclude more rows, put a JSON array of unique `publisher_id_sha256`
strings in a private file. Only otherwise available IDs are accepted.
Add `--withhold $file` to **every** command, including the frame count.
For multiple draws, maintain one reservation ledger across them.
No command sees a previous study automatically.

Record the resulting `frame_sha256`, the tool revision, input hashes,
Unicode version, review decisions and remaining counts. Describe the
restricted population. The screen disproportionately affects BIG-Bench
Hard and cannot establish independence or exclude training exposure.

## 2. Fix the design and draw once

Before looking at assignments, freeze the target population, [sample
sizes](../paired-study-size/README.md), claims, grading rules and how a
single independent seed will be obtained. For example, specify a future
public randomness source and exact observation time. Archive the original
seed bytes and use their SHA-256 digest. The tool can reproduce a choice.
It cannot verify that nobody tried multiple seeds.

Save a UTF-8 JSON object at `$plan` with exactly these fields.

| Field | Value |
|---|---|
| `schema_version` | Integer 1 |
| `frame_sha256` | Digest from step 1 |
| `seed_sha256` | 64 lowercase hexadecimal digits |
| `counts` | Object mapping each selected family to a positive integer no greater than its available count |

For example, `{"bbh":40,"gsm8k":60}` illustrates the counts format.
Choose actual sizes separately. Supply a new private path for `$draw`.

```powershell
python tools/draw_muse_sample.py @inputs --plan $plan --output $draw --json
python tools/draw_muse_sample.py @inputs --plan $plan --check $draw --json
```

Record `draw_plan_sha256` and `draw_sha256`. The output contains
fingerprints and assignments. Keep it private. Replaying a draw requires
its exact bytes. Changing the plan or population requires a new review.
Never redraw because a task is difficult, slow or failed.

## 3. Check all drafts together

Prepare [unscored manifests](../../../../docs/muse-benchmarks.md#register-the-comparison-before-inference)
for the same Muse deployment, one per drawn suite. Copy each study's
`benchmark`, `source_sha256` and ordered `pairs` unchanged. Include the
draw digest and its parallel `first` array in the frozen execution
protocol. Each position specifies which arm receives a fresh request
first. Keep baseline requests free of guidance and earlier responses.

For two suites use both manifests in one command.

```powershell
$drafts = @('--manifest', $first, '--manifest', $second)
python tools/draw_muse_sample.py @inputs --plan $plan --check $draw @drafts --json
python tools/draw_muse_sample.py @inputs --plan $plan --check $draw @drafts --expect-batch $approvedDigest --json
```

The first check returns `draft_batch_sha256`. Record it independently
before inference. Use that reviewed value as `$approvedDigest` on replay.
The digest binds the draw and all draft fields. Manifest file order is
irrelevant. Pair order is significant. Without manifests the check verifies
only the draw. Registration, actual delivery, grading and order verification
against runtime evidence remain separate.

## Assignment method

Like [Inspect's seeded dataset shuffling](https://inspect.aisi.org.uk/datasets.html),
the draw is reproducible. It uses its own versioned order. Within each
family, sort by SHA-256 of compact UTF-8 JSON
`["muse-publisher-draw-v1",seed_sha256,family,"sample",publisher_id_sha256]`,
breaking ties by publisher digest. Take the requested prefix. Sort just
those IDs again using `"lead"` instead of `"sample"`. The first half
lead with the collection. For an odd count, add one collection lead when
the digest for purpose `"extra"` and an empty ID is odd. The other tasks
lead with the default condition. Do not apply a test requiring an exact
half split to odd counts or pool the separate suite allocations as one
randomized block.
