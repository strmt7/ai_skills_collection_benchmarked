---
name: azure-files-directory
description: List files and directories in Azure Files SMB shares using the azure-storage-file-share Python SDK. Use for ShareDirectoryClient paths, incomplete listings and nested traversal.
license: MIT
---

# List a directory in Azure Files

Confirm whether the caller uses a mounted SMB path or the Azure Files SDK. For a mount, use the operating system's file APIs. For the SDK, resolve the file endpoint, share, optional snapshot and directory relative to the share. Keep that identity stable throughout the walk.

## Start with a configured client

Use the application's existing service or share client. With azure-storage-file-share 12.27.1, the service constructor requires `token_intent` for token credentials. Verify the intended access mode with the application owner. Do not add a backup intent solely to make construction succeed.

Call `share.get_directory_client(path)` and pass the result to [the direct-child iterator](examples/listing.py). A share client lists neither all shares nor all descendants through that call. The SDK pager can fetch multiple pages. An exception while iterating means the listing is incomplete. Keep it distinct from a successful empty listing.

## Walk a directory tree

Use `walk_files(directory, max_depth=...)` from the same example when descendants are required. The starting directory is depth zero. Choose a modest depth budget appropriate to the tree. The walk visits one branch at a time and keeps one active pager per level. It requests 256 entries initially. Later requests can adopt the page size returned by the service. If a directory would exceed the budget, the walk raises `OverflowError`.

The iterator yields paths relative to the starting directory, such as `reports/april.csv`. The SDK already decodes encoded names. Decoding again can turn a literal `%20` into a space. Keep the root client open until iteration finishes. If stopping early, close the generator to release active child clients and mark the result incomplete.

For a consistent view, start with a client bound to a share snapshot. Child clients inherit it. A live listing can change while paging.

## Resume a snapshot inventory

Restarting a streaming walk can yield files already processed. For a large listing that must survive interruptions, use [the SQLite inventory](examples/inventory.py) with one writer and a dedicated local database. Supply a snapshot-bound directory client. Run from the examples directory.

```python
from pathlib import Path
from inventory import inventory

complete = inventory(directory, Path("snapshot.sqlite"), max_depth=12, max_pages=50)
```

Each call handles up to 50 pages in this example. If it returns `False`, call it again with the same database, snapshot, directory and depth. Only after `True` should consumers use `SELECT path FROM files ORDER BY path` as a complete inventory. A finished database needs no further requests. Use a new database for a new snapshot.

The helper saves names, pending directories and the opaque continuation marker in one transaction per page. An empty page with a marker still has more work. A failed page can be requested again without replaying committed pages. Retry transient errors after resolving their cause. Investigate repeated markers, duplicate entries or depth errors before restarting. Never treat a partial listing as evidence of deletion.

Files and directories share one path namespace. A duplicate path, even with a different kind, rolls back the entire page. Check the source response and the checkpoint before retrying. Do not ignore a uniqueness error.

The first run on an older inventory upgrades the dedicated database in one transaction. Allow disk space and time to index existing directory paths. Back up the closed database before upgrading and keep all writers on the same version. The `files` query still works through a read-only view. A conflicting legacy path aborts the upgrade without advancing the listing. Rebuild inconsistent inventories from the same snapshot in a fresh database.

Budget local disk for names, directory work and marker history. This checkpoint covers listing only. Make any downstream file processing independently safe to repeat.

Test a directory with no files, multiple pages, a nested directory and an error on a later page. Confirm that file processing never consumes a directory entry or treats partial results as proof that a remote file was removed.
