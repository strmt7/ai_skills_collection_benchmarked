# Finding existing code and managing context

Ten source entries and their 13 files were reviewed. See [the record](review.json)
for the source revisions, content hashes and individual decisions. Two MIT
guides have experimental alternatives. The other eight retain their original
project boundaries and still need revision decisions. None has a model score.

## What changed

- [Search before implementing](../../../../included/improved/skills/search-first-current/SKILL.md)
  asks the reader to identify the relevant source revision and check a real
  caller before reusing a helper. The same literal appeared in the staged
  version and an untracked file but disappeared from tracked working files.
  Pattern search also found an unrelated name. See the [Git search options](https://git-scm.com/docs/git-grep).
- [Managing context](../../../../included/improved/skills/context-budget-current/SKILL.md)
  separates installed material, automatic listings, expanded instructions
  and observed usage. It keeps required tools and verification intact.
  A file count or a generic token estimate cannot distinguish these costs.

The regression exercise used [pytest parameterization](https://docs.pytest.org/en/stable/example/parametrize.html)
to compare both paths with independently specified values and exceptions.
The paths agreed on an incorrect zero result when they shared the same defect.
Only one path failed when the defect was confined to a wrapper.

The timing exercise rejected unequal work before measurement. Moving preparation
inside the timed expression changed setup calls from three to fifteen for the
same fifteen operations. Record this choice and the garbage collection policy
when using [timeit](https://docs.python.org/3/library/timeit.html). No speed
comparison was attempted.

## Observations

In the [routing comparison](routing.json), first choices on 34 earlier tasks
changed from 27 to 28 correct. The top three retained 32 targets and all eight
short queries kept their first choice. Adding documents moved an existing
mutation testing result ahead of another guide. All 37 prior exact lookups
retained their descriptions and paths.

On eight additional tasks, five first choices and all eight top-three lists
included the target. Seven of ten earlier unrelated requests and four of four
new unrelated requests still produced suggestions. Treat matches as candidates.
Inspect the caller's goal before opening a guide and skip unsuitable results.

The same offline client listed 42 entries with direct installation and four
with the library, including three mandatory tools. Neutral listings occupied
3,264 and 600 bytes respectively. Project instructions added 80 and 307 bytes
respectively. These measurements omit later lookups and expanded guides.
Scripted replies tested explicit requests for the two new wrappers and the
library router. They cannot establish automatic selection, total token cost
or any improvement in task outcomes.

## Replay

The two provenance files were taken from the locked Git blobs. A trial
copy from a Windows checkout added carriage returns while leaving both
normalized hashes unchanged. The final archives were rebuilt from Git
bytes and checked separately. For any new alternative, verify both the
catalog digest and the original byte sequence before packaging. Use the
historical catalog revision when the source has advanced.

Run the following from the repository root with Git and the project test
dependencies available. The fixture uses disposable storage and no network.

```sh
python -I -B artifacts/research/2026-12-16/portable-guidance/controls.py
```

Compare the resulting JSON with [controls.json](controls.json). See the
[frozen protocol](protocol.md) and [additional prompts](prompts.json).
The package input tree is a local snapshot taken before recording these
observations. The comparison bundle contains both library archives, earlier
prompts and a replay program. Check the recorded digests first. Rebuild and
repeat on a published revision before distribution. Keep the prompts out of
any confirmatory evaluation.
