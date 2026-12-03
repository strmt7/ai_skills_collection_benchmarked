# Transfer native source topology

Transfer a complete baseline and submission from closed, controller-owned
POSIX trees. Stop all subject processes before projection. The handoff
preserves ordinary file bytes, the portable Git executable bit and supported
symlinks. The archive carries changed byte payloads. The topology sidecar
records how to reconstruct the native file kinds.

## Project the source trees

In the commands below, `baseline_tree` and `submission_tree` are the original
source directories. Set `work` to a separate private location with room for
the projections, archive and restored byte tree. Set `native_tree` to a fresh
output path for the reconstructed source. Supply the same frozen policy to
both projections when running a declared task. Omitting `--policy` uses the
small local-control defaults. An explicit policy file must fit within the
16 MiB manifest size bound.

```sh
mkdir -p "$work"
python tools/transfer_benchmark_topology.py project \
  --source "$baseline_tree" --output "$work/baseline" > "$work/baseline-projection.json"
python tools/transfer_benchmark_topology.py project \
  --source "$submission_tree" --output "$work/submission" > "$work/submission-projection.json"
```

Each projection produces `tree/`, `capture.json` and `topology.json` in its
output directory. Retain the capture and topology SHA-256 values from the
projection receipts independently of the payload. The byte tree stores a
symlink target as ordinary file bytes. The sidecar records the path's native
kind and binds itself to the corresponding capture.

## Seal and restore the byte handoff

Use both exact capture manifests as shared arguments. The `seal` subcommand
verifies the entire submission byte tree and writes a new archive at the
specified path. The `restore` subcommand checks the archive against the
digest in the seal receipt and rebuilds the exact submission byte namespace.

```sh
python tools/transfer_benchmark_submission.py \
  --baseline-manifest "$work/baseline/capture.json" \
  --submission-manifest "$work/submission/capture.json" \
  seal --submission-tree "$work/submission/tree" --bundle "$work/delta.tar" \
  > "$work/seal.json"

archive_sha256=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["archive_sha256"])' "$work/seal.json")
python tools/transfer_benchmark_submission.py \
  --baseline-manifest "$work/baseline/capture.json" \
  --submission-manifest "$work/submission/capture.json" \
  restore --baseline-tree "$work/baseline/tree" --bundle "$work/delta.tar" \
  --archive-sha256 "$archive_sha256" --output "$work/restored" > "$work/restore.json"
```

## Materialize the native source

Supply the submission capture, topology and recorded topology digest to the
same invocation. Materialization validates the topology and transport
namespace before creating the output. It verifies each payload as it restores
the file and removes incomplete output on failure.

```sh
topology_sha256=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["topology_sha256"])' "$work/submission-projection.json")
python tools/transfer_benchmark_topology.py materialize \
  --tree "$work/restored" --capture "$work/submission/capture.json" \
  --topology "$work/submission/topology.json" \
  --topology-sha256 "$topology_sha256" --output "$native_tree"
```

Supported symlinks use relative in-tree paths to ordinary files or directories
through ordinary directories. The command rejects missing targets, link
chains and targets outside the tree. The topology sidecar records executability. Ownership
and full native permission modes are outside the format. The commands report
JSON validation results and exit with status `2` on a reported failure.

## Choose limits for larger inputs

The unversioned policy admits up to 16,384 files. Version `2` admits up to
24,576 and version `3` up to 69,632. Set `policy_version` explicitly when
selecting either larger limit. Byte captures use `collection_version` 1.
All three policies share the byte, path, directory and timeout ceilings.
The local default uses at most 2,048 files, 2,048 directories and 64 MiB total.

For a large regular file, add the same `--max-native-file-bytes` to both
projection commands. The value bounds the logical file and must fit between
the policy's per-part byte limit and total byte limit. It selects topology
version `2` and reserves `.native-source-chunks`. The first part retains the
original path. Additional parts receive stable names in the reserved
subdirectory. Each part counts toward the transport file and path budgets.
Materialization checks each part and the reassembled file's SHA-256.

Budget space for the source, projection, archive, restored byte tree and
reconstructed source. Keep the exact policy and all three capture, topology
and handoff digests in each qualification receipt. The Metabase control checked for at least
1.7 GB for five representations and filesystem overhead. The GitLab
reproducer stages at most two large representations at a time and requires
about 1.43 GB of free storage in addition to the retained inputs.

## Verified source controls

| Source | Linux control | Evidence |
| --- | --- | --- |
| Bats | 376 blobs, 32 executables and 10 links; the restored CLI resolved file and directory links | [Native topology](../artifacts/research/2026-12-02/native-source-topology/review.json) |
| TanStack Query | 2,349 blobs and 2,351 transport parts; scoped Prometheus and Nx controls also restored their oversized inputs | [Large regular files](../artifacts/research/2026-12-02/native-large-files/review.json) |
| Metabase | Version 2 policy with 18,000 files, 4,500 directories, 269,111,560 bytes and 300 seconds; restored 17,897 blobs, 54 executables and 17,898 parts | [Controls](../artifacts/research/2026-12-03/large-source-collection-policy/controls.json) · [Reproducer](../artifacts/research/2026-12-03/large-source-collection-policy/reproduce.py) |
| GitLab | Version 3 policy with 66,000 files and 12,200 directories; restored 65,786 blobs, 12,102 directories, 282 executables and 12 links across 65,787 parts and 503,660,899 bytes | [Controls and reproduction](../artifacts/research/2026-12-03/gitlab-source-handoff/README.md) |

The GitLab control used 4,144,124 projected path bytes and a 10,336,867-byte
capture. The reproducer verifies the archived source and one exact Git blob
before checking the original tree and the final native result. Windows
collection, publisher runtime and original evaluator qualification have
separate evidence. [Development handoff](development-status.md)
