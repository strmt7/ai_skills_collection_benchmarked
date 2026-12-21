# Azure Storage Python review

These findings concern four pinned Microsoft examples. The [inventory](upstream.json)
compares all eight locked files with twelve files at the checked upstream head.
Each upstream blob was verified against its Git object ID. The locked text matched
the mirrors after normalizing line endings and removing spaces on otherwise empty lines. Python fences were parsed with
CPython 3.14.10, including intentional negative examples. Parsing checks syntax only.

| Package | Finding and practical check |
| --- | --- |
| Blob | Acceptance item 4.3 rejects a supported call. A container client can download a named blob. The SDK built the expected GET for sample.txt. Check the owning client and arguments before moving a call. |
| File Share | The illustrated token-based service constructor omits a required token_intent. This SDK rejected it locally. Verify that the application's intended access mode is supported before choosing constructor options. |
| Data Lake | The sample's six-byte ASCII chunks hide the difference between bytes and characters. Advance by the encoded byte count. The check appends five ASCII bytes and a two-byte character at positions 0 and 5, then flushes at 7. |
| Queue | The two consecutive updates discard the returned message. The checked upstream head still shows this pattern. Each update returns a new receipt. Pass the returned message to the next update or delete. Reusing the original sends the first receipt again. |

For a queue consumer the sequence after receiving a message can be as short as

```python
current = queue.update_message(message, visibility_timeout=60)
current = queue.update_message(current, content="done", visibility_timeout=60)
queue.delete_message(current)
```

Only delete after the work has succeeded. If an update fails, reconcile ownership
before retrying. Make the work safe to replay if it succeeds but deletion fails.

## Reproduce locally

From the checkout root in a fresh Python 3.14 environment run

```text
python -m pip install --only-binary=:all: --require-hashes -r artifacts/research/2026-12-18/storage-contracts/requirements.lock
python -m pip check
python -I -B artifacts/research/2026-12-18/storage-contracts/check_storage.py
```

Compare parsed stdout with [observed.json](observed.json). The local transport
supplies synthetic update responses and stops other requests before delivery.
The final two queue requests are negative controls. These observations show
request construction, not service acceptance, successful writes or model gains.
Asynchronous clients, live service behavior and remaining examples are unqualified.
