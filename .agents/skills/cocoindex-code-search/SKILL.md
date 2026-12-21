---
name: cocoindex-code-search
metadata:
  mandatory: false
  trigger: on_demand
description: Find unfamiliar code by concept with CocoIndex Code and confirm hits in live source.
---

# CocoIndex Code search

For semantic navigation, execute the reviewed
`tools/search_semantic_corpus.py` adapter against a corpus bound to this exact
Git root and current selected source bytes. Read its help and provider/cache
rules. Keep exact filenames, symbols, strings, counts and small known scopes on
direct `rg`. Do not manufacture an irrelevant query.

For a fresh provider, follow the reviewed
[local-only installation and search guide](../../../toolchains/cocoindex-code/README.md).
Use `./dev.ps1 cocoindex` to provision, index explicit source prefixes and
write native search receipts. Its admitted local CPU build disables remote
model code. Providers and models stay inside the collection clone; indexes and
receipts stay inside the selected source project's `.venv`. Use `--root` for an
explicit target project, preserving source and provider checkout identities.
Repository maintenance still targets this checkout.
Existing providers still require explicit version, source and cache review;
never overwrite them or relax admission to make an installation succeed.

Retain actual JSON search output. The adapter checks source freshness, the local
CPU model's pinned bytes, returned path scopes and source spans. Installation or
an index marker is not evidence of use. Start with at most five candidates and
confirm relevant hits with exact live source reads. A ranking is not completeness.

Use isolated reviewed provider and cache paths explicitly. Refresh only for a
relevant source change. Never index secrets or unrelated ignored input, upload
private source, overwrite another repository's MCP registration, or interfere
with its daemon/index. If unavailable or stale, diagnose and disclose the exact
failure. Verify any alternative against current sources. Never
claim an unexecuted search. This is a development tool, not a runtime dependency,
agent efficacy benchmark or delegation permission.
