# Karpathy upstream review

The collection's pinned general coding baseline is a third-party adaptation of
Karpathy's observations maintained at `multica-ai/andrej-karpathy-skills`.
On 27 December 2026, the GitHub connector resolved its default HEAD and
the three official repositories below to the [same four revisions recorded
on 18 December](../artifacts/research/2026-12-18/reference-input/upstream.json).
The pinned file at `2c606141936f1eeef17fa3043a72095b4765b9c2` and the
local reference both matched Git blob `6a62d0441753157ca6ca50479e490c2948033adb`.
The adaptation declares MIT in frontmatter.

## Reproduce a historical reference

The [current Muse comparison](muse-benchmarks.md) has only two conditions.
Neither receives this historical reference. To check the older protocols,
restore and verify the input from the checkout root.

~~~powershell
.\dev.ps1 python tools/prepare_karpathy_baseline.py --json
.\dev.ps1 python tools/prepare_karpathy_baseline.py --check --json
~~~

Both commands verify the default and reference skill lists in the two historical
development protocols. The first downloads the exact file from GitHub only
when missing. The second needs no network. If the cached bytes differ, both
commands stop and preserve the file for inspection.

Keep the reference in controller storage at
`.venv/research-state/karpathy-baseline.md`. Only the reference arm should
receive these instructions. Never install them globally or copy them into the
default workspace. Record the full effective context separately. File identity
alone cannot prove what a model saw or how well it performed.

## Primary sources

The 18 December metadata snapshot listed 63 repositories on Karpathy's
account. The latest check covered only the heads below and the adaptation.
It cannot establish the absence of other instruction files.

| Official source | Resolved default HEAD | Relevant observation |
|---|---|---|
| `karpathy/autoresearch` | `228791fb499afffb54b46200aca536f79142f117` | `program.md` separates editable training code from a fixed evaluator, begins with an unchanged baseline, limits each experiment and logs crashes/discards |
| `karpathy/nanochat` | `92d63d4e8bb4df75c3b71618f31ddde2378b2bcd` | Metadata `pushed_at` is newer than default-HEAD commit time; revision selection must resolve actual refs rather than treating activity timestamps as code updates |
| `karpathy/karpathy.github.io` | `717b06d57b7834e27ca4bd55bda0a79d16dddeca` | The 2026 post inventory includes `2026-02-12-microgpt.markdown`; no general replacement skill baseline was established by this inspection |

Primary links: [original research repository](https://github.com/karpathy/autoresearch),
[pinned experiment instructions](https://github.com/karpathy/autoresearch/blob/228791fb499afffb54b46200aca536f79142f117/program.md),
[official profile](https://github.com/karpathy),
and [pinned third-party skill](https://github.com/multica-ai/andrej-karpathy-skills/blob/2c606141936f1eeef17fa3043a72095b4765b9c2/skills/karpathy-guidelines/SKILL.md).
The original X post could not be read through the browsing tool (HTTP 403);
its content was not independently reverified or quoted here.

Generalizable lessons for this collection are a fixed external evaluator,
an unchanged first baseline, bounded trials and an explicit failure ledger.
They do not justify importing the training-specific metric, a perpetual loop,
destructive branch resets, or an assumption that this host has the required GPU.
For coding-skill experiments, retain failed attempts as distinct statuses and
missing metrics as null, rather than ranking a crash's placeholder zero as a win.
