---
name: azure-datalake-append
description: Append and flush files with the Azure Data Lake Storage Gen2 Python SDK. Diagnose incorrect byte offsets, missing tails and retries in DataLakeFileClient writes.
license: MIT
---

# Append bytes to a Data Lake file

Use this for an existing file in a hierarchical namespace. Resolve its file system and path through the DFS endpoint. For a complete replacement choose the upload API with an explicit overwrite policy. Never create or truncate a file just to discover its length.

## Establish a single writer

Establish exclusive write ownership **before** reading the committed length. Keep it through the final flush. Resolve previously staged data first. A length check cannot detect a same-length replacement or an uncommitted tail.

- With a file lease, pass the active lease ID as `lease=`. The helper checks the committed length under that lease before consuming input and sends the ID with every append and flush. The caller manages renewal and release.
- With an external lock, verify the expected file and committed length under that lock before calling the helper. Omitting `lease` skips the property read. This requires all writers to respect the same lock.

## Track the next byte

[The synchronous example](examples/append.py) uses azure-storage-file-datalake 12.26.1. Supply bounded byte chunks within the service's request limit. Encode text before counting. For an existing five-byte prefix, appending `é` in UTF-8 starts at 5 and ends at 7. Flush at 7. The helper does not flush empty input.

## Resolve an uncertain flush

Before writing, persist the file identity, committed prefix checkpoint, byte interval and SHA-256 of the bytes to append. Keep the payload available for recovery. For a stream, compute this record while preparing each bounded batch. Do not derive the expected digest from the file being checked.

If a flush times out, it may already have committed. Keep exclusive ownership. If ownership was lost, regain it and validate the file and prefix against the saved checkpoint first. A matching tail cannot identify the writer or prove the prefix is intact.

Run [the read-only verifier](examples/verify_tail.py) for a nonempty append. For example, from the examples directory, when the saved interval is `[5, 14)`:

```python
from verify_tail import verify_tail

verified_end = verify_tail(file, 5, 14, expected_sha256=payload_digest, lease=lease_id)
```

The verifier checks committed length, pins the read to the observed ETag and hashes only the appended range. For an external lock, omit the lease. Keep the lock through checkpoint persistence.

| Observation | Action |
| --- | --- |
| The exact tail is committed | Persist the verified end. Do not append again. |
| The length is still the old offset | Check for staged bytes. Do not assume the previous append failed or blindly flush unknown data. |
| Length or digest differs, a read fails, or the version changes | Keep the prior checkpoint. Resolve the discrepancy before writing again. |

Test a stale checkpoint, a lost lease, a nonempty prefix, empty chunks, multibyte text, failure between chunks and a lost flush response. Reject fractional and boolean offsets before sending any request. Confirm the prefix survives and the payload appears exactly once.
