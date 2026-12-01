# Local benchmark image archives

Use the [native runtime declaration](native-benchmark-controller.md) to select
an archive when the exact publisher image is unavailable from the registry.
Supply the expected image configuration digest from the frozen publisher
manifest and the SHA-256 of the archive.

The archive must contain one untagged Linux AMD64 image. The validator accepts
the legacy flat archive and Docker's OCI save layout. OCI saves can use a plain
or gzip-compressed tar and can contain plain or gzip-compressed layer blobs.
The validator streams the OCI layout, checks the content-addressed blobs, and
verifies that both manifests name the same image and ordered layer contents.

Use [the work order](../data/development_plan.json) for the recorded publisher
manifest and archive observations. Whole-task setup and scoring use the
separate native benchmark admission controls.
