# Transfer native source topology

Use the POSIX projection with a closed, controller-owned source tree. Stop all
subject processes before projecting their output. Supply the task's frozen
collection policy with `--policy`, or omit it for the default policy in a
local control. Use a fresh output directory for each command.

```sh
mkdir -p "$work"
python tools/transfer_benchmark_topology.py project \
  --source "$baseline_tree" --output "$work/baseline"
python tools/transfer_benchmark_topology.py project \
  --source "$submission_tree" --output "$work/submission"
```

Each projection contains `tree/`, `capture.json`, and `topology.json`.
The v1 byte capture stores symlink targets verbatim as ordinary file bytes.
The versioned sidecar identifies which entries are links and which ordinary
files have Git's executable bit. Retain the submission's reported
`topology_sha256` independently of the payload.

Use the existing v1 `seal` and `restore` operations with those byte trees
and capture manifests. Verify the archive using its controller-recorded
digest. Then materialize the restored bytes on the POSIX grader host.

```sh
python tools/transfer_benchmark_topology.py materialize \
  --tree "$restored_bytes" --capture "$work/submission/capture.json" \
  --topology "$work/submission/topology.json" \
  --topology-sha256 "$submission_topology_sha256" --output "$native_tree"
```

Materialization checks the sidecar, capture, and file bytes before granting
execute permissions or creating the corresponding link. The supported link
scope is a relative path to a captured regular file or directory through
ordinary directories. A missing target, a chain of links, or a target
outside the tree causes rejection. Captured metadata preserves the portable
Git executable bit. Native ownership and full POSIX permission modes remain
outside this format.

The Linux control restored all 376 pinned Bats blobs, including 32 executable
files and 10 links. The restored Bats CLI passed a test resolving both file
and directory links. Windows subject capture and controller integration
require separate qualification. [Native evidence](../artifacts/research/2026-12-02/native-source-topology/review.json) · [Development handoff](development-status.md)

## Large regular files

Use the same explicit `--max-native-file-bytes` value when projecting the
baseline and submission for a large-file control. The value is a bound on a
logical regular file and must fit within the selected collection's total byte
budget. The option selects topology version 2. Each transport part must still
fit the v1 capture's per-file limit.

```sh
python tools/transfer_benchmark_topology.py project \
  --source "$submission_tree" --output "$work/submission" \
  --policy "$collection_policy_json" --max-native-file-bytes "$native_file_limit"
```

The first part occupies the original path in the byte tree. Additional
parts have stable names under the reserved `.native-source-chunks` directory.
The byte handoff can reuse unchanged parts. Every part counts toward the
transport file and path budgets. Source trees using the reserved directory
require different handling. Materialization verifies every part and the
reassembled file digest and restores the original path.

The full pinned TanStack Query tree passed this path with 2,349 Git blobs and
2,351 transport files. The actual oversized Prometheus fixture and largest
pinned Nx blob passed scoped controls. Each control used an explicit bound for
its input and retained the v1 transport constraints.
[Large-file evidence](../artifacts/research/2026-12-02/native-large-files/review.json)

## Larger file inventories

Set `policy_version` to `2` in a new, explicit collection policy to allow a
declared `max_files` of up to 24,576. The earlier policy shape continues to
allow up to 16,384. The versioned policy uses the same path, byte, directory
and timeout bounds. The byte capture format still uses `collection_version`
1. A version 2 topology sidecar independently describes split file contents.

The full pinned Metabase tree used `max_files` 18,000, `max_directories` 4,500,
`max_total_bytes` 269,111,560 and a 300-second timeout. The original 16,384
limit rejected the complete source. The opt-in policy restored all 17,897
Git blobs and 4,485 directories, including 54 executable files. Its one large
file used two parts, for 17,898 total transport files. The final tree matched
every original Git blob and executable bit. [Source handoff controls](../artifacts/research/2026-12-03/large-source-collection-policy/controls.json)

Prepare a new policy for the prospective scope and use it for the baseline
and submission. Budget separately for the original source, byte projection,
archive, restored byte tree and reconstructed source. The Metabase control
required at least 1.7 GB of free storage for the five representations and
filesystem overhead. Keep the exact policy and all three capture, topology
and handoff digests in the receipt. [Reproducer](../artifacts/research/2026-12-03/large-source-collection-policy/reproduce.py)

The exact GitLab tree inventory has 65,786 files and needs at least 65,787
transport parts. Its 503,660,899 bytes and 4,144,124 projected path bytes fit
the existing byte ceilings. Its object count exceeds both admitted policy
versions. Qualify an explicit larger scope against the complete tree and
budget for five representations, Git metadata and filesystem overhead.
Windows transfer and common publisher admission remain separate steps.
[Exact GitLab inventory](../artifacts/research/2026-12-03/large-source-collection-policy/controls.json)
