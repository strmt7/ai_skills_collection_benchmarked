# SWE-bench Multilingual readiness

Can the current SWE-bench harness read the full test split, and what
does it count as a fix? We checked the [original 300 tasks](https://huggingface.co/datasets/SWE-bench/SWE-bench_Multilingual/tree/846e647b9f33c0b51b739d005d13d85493c9af09)
with [SWE-bench 5.0.2](https://pypi.org/project/swebench/5.0.2/).
This check ran no model, task script, container or repository test.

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
  the [300 Linux/AMD64 manifests](linux-amd64.txt) separately. Their
  availability and execution still need verification.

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
