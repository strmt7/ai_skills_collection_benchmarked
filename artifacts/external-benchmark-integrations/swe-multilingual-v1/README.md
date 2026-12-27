# SWE-bench Multilingual readiness

Can the current SWE-bench harness read the full test split, and what
does it count as a fix? We checked the [original 300 tasks](https://huggingface.co/datasets/SWE-bench/SWE-bench_Multilingual/tree/846e647b9f33c0b51b739d005d13d85493c9af09)
with [SWE-bench 5.0.2](https://pypi.org/project/swebench/5.0.2/).
The full-split check uses metadata and the publisher's grader. A separate
[execution check](#can-a-real-repair-be-graded) ran 20 development tasks
in containers. Neither check ran a model.

## What we verified

- The publisher's loader and test specification builder accepted all
  300 tasks. All 19 referenced log parsers were registered. Parser
  registration alone cannot establish that real logs will parse correctly.
- The [announcement](https://www.swebench.com/multilingual.html) says
  42 repositories. Its issue-count table has 41 distinct repository
  names, with exactly the same per-repository totals as this revision.
- The split declares 433 cases expected to change from failing to passing
  and 10,207 expected to stay passing. **26 tasks lack the second kind.**
  A resolution on those tasks provides limited evidence about regressions.
- All 300 container references use the mutable `:latest` tag. We recorded
  the [300 Linux/AMD64 manifests](linux-amd64.txt) separately. The other
  280 environments still need execution checks.

We fed synthetic test statuses for the actual case names into the native
grader, downstream of log parsing. All 1,748 controls reproduced the
following decisions. These numbers count checks. They do not measure solved issues.

| Status supplied | Tasks checked | Native decision |
|---|---:|---|
| All named tests passed | 300 | Resolved |
| No results, one missing fix or one skipped fix | 300 each | Unresolved |
| One existing passing test failed | 274 | Unresolved |
| One existing passing test was skipped | 274 | Resolved |

Keep the native result intact. Report new skips and lost test coverage
separately. Before crediting a model, check the unchanged and reference
patches in separate fresh environments, preserve both logs and keep
infrastructure failures separate from unsuccessful patches.

## Which tasks are reserved?

Sort repositories by SHA-256 of compact JSON `[dataset revision, repository]`.
Use ranks 0, 3, 6 and so on for development. Reserve all other repositories.
Each task stays with its repository. No skill, problem text, solution,
test outcome or model prediction enters the allocation.

| Group | Repositories | Tasks | Reference patches with multiple file headers |
|---|---:|---:|---:|
| Development | 14 | 124 | 41 |
| Holdout | 27 | 176 | 70 |

We counted diff headers for context after assigning the groups. Multiple
headers do not prove every correct solution needs multiple edits. Public
tasks may be familiar to a model even when held out here.

## Can a real repair be graded?

Among development tasks with regression cases, the smallest reported
Linux/AMD64 image belonged to Carbon. We took every such Carbon task
whose publisher patch had multiple file headers, ordered by Docker Hub
platform size then task ID. All three remain development tasks.

The [subsequent Muse rehearsal](../../research/2026-12-27/muse-repair/README.md)
used only the environment that passed all controls.

Each row compares a fresh unchanged checkout with a separate checkout
using the publisher's repair. Both receive the original evaluation script.
The [recorded controls](carbon-controls.json) include the native verdict,
test command exit, and a digest of every parsed case and outcome.

| Carbon issue | Unchanged passes | Reference passes | Native reference verdict | Environment decision |
|---|---:|---:|---|---|
| 3005 | 34/35 | 35/35 | Resolved | Ready for a submission check |
| 3041 | 65/67 | 66/67 | Resolved | Hold. One additional test failed in both runs. |
| 2813 | 3/4 | 2/4 | Unresolved | Hold. Dependency setup failed offline. |

For 3041 the extra case compared dates in 2024 and 2026. All 66 named
cases passed after repair, but the command still exited 1. For 2813
Composer could not update offline and the reference needed `psr/clock`,
absent from the lock file. Preserve these results when investigating
the environments. Do not remove tests or count setup failures as model losses.

We then took all [seven remaining Carbon tasks](carbon-navigation.json)
in the development group. Each had regression cases. On the unchanged
checkouts, eight of 312 named cases failed. With the reference repairs
all 312 passed, with no additional tests or missing cases. In a separate
editor check, inserting a blank line in each of two files preserved all
the original outcomes on each task. These controls qualify the
[navigation study](../../../docs/muse-navigation.md). They measure the
environments and editor only.

### Can the same controls qualify a second project?

We checked [all ten PHP-CS-Fixer issues](fixer-transfer.json) in the
development group. Four are eligible for the [transfer study](../../../docs/muse-transfer.md).
The reference passed all 396 named cases across those issues. The unchanged
checkouts passed 392. A neutral two-file edit reproduced the unchanged
outcomes on each eligible issue.

| Issue | Environment decision |
|---|---|
| 7523, 7998, 8064, 8075 | Eligible. Each had one failing case before repair. |
| 7663, 7875 | Hold. An additional case was skipped in both runs on each issue. |
| 7635 | Hold. Both commands exited 2. The parser returned 82 of 87 results before repair and none after. |
| 8256 | Hold. Only 26 of 27 results parsed before repair. |
| 8331, 8367 | Hold. Both runs parsed 23 of 29 and 151 of 157 results respectively. |

Fresh runs reproduced all six holds. A null verdict records an incomplete
log. The two references with skipped tests received native credit, but
neither environment passed our additional checks. Revisit these holds
separately if the upstream harness changes.

### Replay one pair of controls

Use the dataset below, a Windows host and a local Linux/AMD64 Docker
engine. Provision the exact platform digest from the row's `inputs.image`
under `docker.io/`. Save the raw platform manifest bytes from
`docker buildx imagetools inspect --raw` without shell re-encoding.
Verify their SHA-256 against the digest. Set `$runtime` to a private
[runtime declaration](../../../docs/native-benchmark-controller.md)
with `schema_version` 1, absolute `docker_cli` and `image_manifest` paths,
`docker_cli_sha256`, local named pipe `endpoint`, `engine_id` and the
full digest-pinned `image_reference`. Use a new private directory each time.

```powershell
$task = 'briannesbitt__carbon-3005'
$out = ".venv/research/$task-$([guid]::NewGuid())"
uv run --no-project --python 3.14.11 --no-build --with swebench==5.0.2 python -X utf8 -B tools/qualify_swebench_multilingual.py --task $task --parquet $dataset --runtime $runtime --output $out --check --json
```

The runner accepts only these 20 publisher tasks. It uses no
network or host mounts inside the containers. Keep logs and machine
identifiers private. A successful `--check` means both observations
matched, including any failures. Inspect `observed.holds` before proceeding.

## Repeat the check

Save the [pinned Parquet file](https://huggingface.co/datasets/SWE-bench/SWE-bench_Multilingual/resolve/846e647b9f33c0b51b739d005d13d85493c9af09/data/test-00000-of-00001.parquet)
outside the checkout. From the repository root, set `$dataset` to its path.
With [uv](https://docs.astral.sh/uv/) installed, the following command
provisions an isolated Python environment and the optional harness.

```powershell
$check = 'artifacts/external-benchmark-integrations/swe-multilingual-v1/reproduce.py'
uv run --no-project --python 3.14.11 --no-build --with swebench==5.0.2 python -I -B $check --parquet $dataset --check --json
```

The check compares the original Parquet bytes, installed harness source
files and [recorded result](result.json). It does not download tasks,
run Docker or print test cases. The optional harness environment resolves
third-party dependencies separately. The [source record](source-observations.json)
identifies the reviewed wheel and supporting evidence.

## Which images belong to this snapshot?

On 27 December 2026 we read the [Docker Hub tag record](https://docs.docker.com/reference/api/hub/latest/operations/GetRepositoryTag/)
for each task. Every tag referred to an OCI index. We selected the
single active Linux/AMD64 manifest from each index. The 300 distinct
manifests report 186.26 GB in total before accounting for shared layers.
Actual download and disk requirements can differ.

The check joins each task ID to its full image reference by repository
name and verifies the digest of that mapping. For an independent check,
save each tag response under `<repository>.json` without the namespace.
Add `--hub-metadata <directory>` to the command above. Later tag changes
can cause this check to fail. Preserve the old snapshot in that case.
The source record also binds the original observations by hashing a
compact, sorted JSON list of rows. Each row contains the image name
without tag, SHA-256 of the response bytes, index digest, platform
digest and platform size in bytes, in that order.

The [publisher's harness](https://www.swebench.com/SWE-bench/guides/evaluation/)
still receives the original tags in this check. Before any execution,
use the exact [digest references](https://docs.docker.com/reference/cli/docker/image/pull/#pull-an-image-by-digest-immutable-identifier)
for both conditions. Verify the resolved image in a fresh test environment
and stop if it differs. A metadata snapshot cannot verify the layers or
the behavior of an image.
