# Checking maintained inputs before a commit

The [input check](../../../../docs/installation.md#check-proposed-maintained-instructions)
read all 251 files across the [40 selected overlays](selection.json).
The selection matches the [previous study](../package-rebuild/controls.json).
Six other maintained guides and two repairs are outside this selection.
The tree ID identifies a local snapshot. No package or commit was created.

## Windows read comparison

For each pair, read the same tree and catalog IDs in sorted ID order.
Read each overlay separately with the earlier reader. For the other arm,
group paths within the Git argument budget and keep blob batches bounded.
Reverse arm order on alternating pairs. Include input verification in
both arms. Exclude catalog resolution, ZIP writing and model execution.

All eight passes returned the same ordered list of repository paths,
portable Git modes, blob IDs, sizes and raw SHA-256 digests. The
[observations](comparison.json) include the digest of that list encoded as
compact ASCII JSON arrays with no final newline.

| Reader | Git calls per pass | Median of four passes |
| --- | ---: | ---: |
| Individual | 80 | 2.938 s |
| Batched | 2 | 0.291 s |

These are local timings on one Windows host with a warm checkout. Other
selections can require additional batches. The comparison measures file
reads and verification only. Use a committed export and rebuild to check
complete packages. Task performance still requires independent trials.
