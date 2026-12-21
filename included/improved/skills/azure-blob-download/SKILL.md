---
name: azure-blob-download
description: Implement or debug Azure Blob Storage downloads in Python with ContainerClient, BlobClient and StorageStreamDownloader. Use for binary output, range reads and incomplete local copies.
license: MIT
---

# Download a blob without publishing a partial copy

Identify the container, exact blob name, expected version and destination. Treat a slash in a blob name as part of the name. If the task requires directory operations on a hierarchical namespace, check the Data Lake client instead.

## Choose the client you already have

With azure-storage-blob 12.31.1, a container can call `download_blob(name)`. A client already bound to that blob calls `download_blob()`. Both return a downloader. An account client must first resolve the container or blob. Check the installed signature before replacing an existing call.

For large binary objects, use [the streaming copy](examples/download.py) with a fresh, blocking binary stream. The helper leaves it open. It rejects a seekable stream with existing bytes or a nonzero position before fetching. Rewinding alone leaves a stale suffix when the replacement is shorter.

The SDK can report the requested length even after a short write. The helper checks the final position on a seekable stream. For a pipe it checks each chunk write and the total length. Consumers can see partial output on a pipe. Use staging when publication must be all or nothing.

Use one downloader method per transfer. Concurrent range reads require a seekable destination. With `azure.storage.blob.aio`, keep the service client open while consuming the stream. Await both operations, for example `stream = await blob.download_blob(offset=2, length=5)` then `data = await stream.readall()` for a small slice. Check its length and contents against the requested span.

## Commit the result

When replacement is allowed and the intended version has a known SHA-256 digest, use [verified_destination](examples/publish.py) with Python 3.11 or later. Run this from the examples directory with a caller-owned destination directory.

```python
from pathlib import Path
from download import copy_blob
from publish import verified_destination

with verified_destination(Path("report.bin"), expected_sha256=version_digest) as output:
    copy_blob(container, blob_name, output, etag=version_etag)
```

Supply the digest and ETag from the same intended version. Pass the ETag unchanged, including any quotes. The SDK sends `If-Match` on the first request and subsequent ranges. A stale selection or an overwrite during transfer can produce HTTP 412 (`ResourceModifiedError`). Let the error leave the block so the staged file is discarded. Retry the original version or explicitly select a new version and its matching digest. Never silently remove the condition.

Omit `etag` when the caller accepts the latest version at the first read. An ETag identifies a version for conditional requests. Only an independently known digest checks the bytes against the intended content.

The helper closes the staged file and reads it back once before replacement. Use a filesystem that supports atomic replacement. Coordinate concurrent writers separately. Replacement changes file metadata and does not guarantee durability after power loss.

For a range, validate the requested span. A complete range does not prove a complete blob. If resuming, bind offsets to one version or ETag and restart when the source changes.

Exercise empty content, embedded zero bytes, an interrupted write and a changed version. Verify final bytes independently and confirm a failed transfer did not replace the previous file.
