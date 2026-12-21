# Verify Faiss, Nx and Prometheus source restoration

These checks use the frozen SWE-Skills-Bench development selection. No project
code, build, grader or model runs. [Recorded controls](controls.json) include
each original commit, tree, file count and source mode inventory.

| Project | Source bytes | Result |
| --- | ---: | --- |
| Faiss | 7,792,247 | All 936 files and 24 executable bits survived the sealed transfer. |
| Nx | 475,331,687 | Source verified. The workspace rejected the original root `AGENTS.md`. |
| Prometheus | 27,921,087 | Source verified. The workspace rejected the original root `AGENTS.md`. |

## Repeat on a POSIX worker

Use a private temporary directory with at least 3 GiB free in addition to
the Git store. From the collection root, set `work` to an empty, absolute
scratch directory outside the checkout. Use a fresh bare store without
filters or replacement objects. The three public downloads run serially.

```sh
set -eu
: "${work:?Set work to a private scratch directory}"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
store="$work/sources.git"
git init --bare --initial-branch=main "$store"
fetch_source() {
  git --git-dir="$store" -c fetch.fsckObjects=true fetch --no-tags --depth=1 \
    --no-auto-maintenance --no-write-fetch-head "https://github.com/$1.git" "$2"
}
fetch_source facebookresearch/faiss 0759009bd7ddf290170c930c70a722badd05aa7d
fetch_source nrwl/nx b3cb4d826144ceadce28dda7f614fd357bc61fd0
fetch_source prometheus/prometheus df61021436e3aa53917a76ae8a4599d2c7fe6097
checks=artifacts/research/2026-12-18/publisher-source-restoration
python3 -I -B "$checks/reproduce.py" --git-dir "$store" \
  --temporary-root "$work" --output "$work/observed.json"
cmp "$work/observed.json" "$checks/controls.json"
```

The [reproducer](reproduce.py) reads Git objects directly to preserve original
bytes. It checks every regular file and directory against the recursive
[NUL-delimited tree listing](https://git-scm.com/docs/git-ls-tree), then
recomputes the Git root from the filesystem. It repeats that check after
materialization or refusal. The program removes each temporary tree before
starting the next task. The supplied Git store and output remain with the caller.

Preserve both instruction files. An exact source tree and an admissible model
workspace are separate requirements. The two refused tasks remain in the
schedule without scores. Faiss still needs its declared GPU build and grader.
