# Checkpoint a live job

Use one task-local record. Save exact identifiers and short paths to raw
receipts. Keep the record outside personal memory and global hooks.

```text
Scope  Verify report export on main. Wait for the owner's publish approval.
Work   HEAD and input digest match the retained test receipt. Reviews 2/5.
Live   Owned job 481. Last observed running at 14:06 UTC.
Done   Terminal success and report digest match the declared inputs.
Next   Reopen job 481. Inspect its terminal receipt when it completes.
```

A wait timeout leaves the job's last state unresolved. Query its authoritative
service when the handle is missing. For local processes, retain an owned handle
or the PID with its creation identity. Match ownership before cleanup. Preserve
relevant failures and rerun checks whose inputs have changed.
