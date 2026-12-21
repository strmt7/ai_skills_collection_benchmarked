# Azure Storage example checks

Use the [local SDK setup](../storage-contracts/README.md) with its hash-locked
dependencies. From the repository root run

```text
python -I -B artifacts/research/2026-12-18/storage-examples/check_examples.py included/improved/skills
```

The result should match [observed.json](observed.json). The argument is the
parent directory of the four reviewed packages. Use only a trusted checkout
because the checker loads Python modules from this directory.

| Example | What the check observes |
| --- | --- |
| Blob | A client double with the SDK signature streams empty and binary content. An output failure propagates. |
| Data Lake | A file double records append offsets and the flush position. Empty input makes no calls. A later append failure prevents the flush. A flush timeout propagates. |
| Files | SDK directory and file entries pass through a pager with an empty middle page. A late error remains visible to the caller. |
| Queue | A real synchronous client uses the local transport. A failed renewal prevents work. A failed callback prevents deletion. A lost acknowledgement and redelivery produce one effect in the example callback. |

These checks cover the helpers. They do not prove cloud behavior, validate
production storage or establish that a model performs better with the skills.
The in-memory set in the test represents the caller's deduplication contract.
It is unsuitable for durable or concurrent processing.

## Source identity

Each package preserves the catalog version of the original instructions.
The locked Git blobs contain spaces on otherwise empty lines. The catalog
normalizes them. See the [original upstream digests](../storage-contracts/upstream.json)
for the unmodified Git inputs. No source mirror was edited.
