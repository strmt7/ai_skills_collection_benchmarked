# Local benchmark image archives

Use the [native runtime declaration](native-benchmark-controller.md) to select
an archive when the exact publisher image is unavailable from the registry.
Supply the expected image configuration digest from the frozen publisher
manifest and the SHA-256 of the archive.

The archive must contain one untagged Linux AMD64 image. The validator accepts
the legacy flat archive and Docker's OCI save layout. OCI saves can use a plain
or gzip-compressed tar and can contain plain or gzip-compressed layer blobs.
The validator checks each layer's stored digest and its uncompressed content
hash, in the order declared by the image configuration. The OCI validator also
checks that the OCI and Docker manifests identify the same image and layer
order. [OCI layer identity](https://github.com/opencontainers/image-spec/blob/147f9c13cedb47a0c4d9a11a222961073d585877/config.md#layer-diffid)

The pinned Go OCI archive contains 14 ordered layers and 1,734,397,952 bytes
of expanded layer tar data. A small isolated container measured 487,784,448
available bytes on the Linux VFS engine. Move restoration to an isolated engine
with room for the archive, expanded layers and storage-driver working copies.
After import, verify the expected image ID and ordered layer identities before
running the frozen task setup. [Archive and storage controls](../artifacts/research/2026-12-03/native-image-layer-identities/controls.json) · [Docker VFS storage](https://docs.docker.com/engine/storage/drivers/vfs-driver/)

The publisher's exact Go 1.22.5 SDK was recovered from the validated archive.
Its compiler and formatter passed an isolated compile, test, and formatting
control with networking disabled. Publisher replay still requires the image
filesystem, original dependency setup, evaluator and isolated scoring receipts.
[Publisher SDK control](../artifacts/research/2026-12-03/native-image-layer-identities/controls.json)

Use [the work order](../data/development_plan.json) for the recorded publisher
manifest and archive observations. Whole-task setup and scoring use the
separate native benchmark admission controls.
