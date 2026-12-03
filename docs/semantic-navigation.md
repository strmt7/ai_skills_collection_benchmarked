# Source-verified CocoIndex navigation

Use semantic search to locate candidates, then inspect exact source and nearby
tests. Select the files you need before building a search corpus.

## Managed Linux CPU search

The managed Linux x86_64 profile uses CocoIndex Code `0.2.44+catalog.local1`
with CPython 3.13.18 and a pinned local model. Follow the [Linux setup
instructions](../toolchains/cocoindex-code/linux.md), then index the files you
need and retain the search receipt.

```sh
python3 tools/cocoindex_linux_search.py index --corpus .venv/semantic/task-a \
  --prefix tools/search_semantic_corpus.py --prefix docs/agent-tools.md
python3 tools/cocoindex_linux_search.py search --corpus .venv/semantic/task-a \
  --query 'How are returned source spans verified?' --limit 5 \
  --summary --output .venv/research/task-a-search.json
```

New corpora parse `.mts` and `.cts` as TypeScript. Existing indexes remain
queryable. Search verifies hits against exact physical lines in the selected
source, including CRLF files and files with Unicode separators inside a line.
[Linux indexing controls](../artifacts/research/2026-12-03/local-search-runtime-contracts/controls.json)

## Retained Windows client evidence

The 7 October Windows qualification used CocoIndex 1.0.25 and CocoIndex Code
0.2.42 on Python 3.14.8, with a hash-bound local CPU model, offline inference
and usage tracking disabled. Its selected-resource and retrieval receipts
support source navigation. Use the independent benchmark results for claims
about skill effectiveness. [Benchmark results](benchmark-results.md)
The retained corpus selected `included/skills`, `included/improved`, and
`tools`. Test navigation used a separate lookup.

Use [search_semantic_corpus.py](../tools/search_semantic_corpus.py) with the
explicit local provider and a fresh prepared corpus for this retained setup.

```powershell
& .venv/environments/latest-tools/Scripts/python.exe tools/search_semantic_corpus.py `
  --corpus .venv/semantic-corpus/full-resources-v8 `
  --python .venv/environments/cocoindex-current/Scripts/python.exe `
  --provider-dir .venv/research-state/cocoindex-providers-2026-10-07 `
  --model-proof artifacts/research/2026-10-02/cocoindex-model-provision.json `
  --query "ambiguous mutation mapping zero callers false positives" `
  --path "included/improved/skills/genotoxic-current/**" --limit 3 --json
```

The adapter checks the entire selected source inventory before and after the
query, verifies the pinned model bytes, clears inherited CocoIndex host/database
mappings, and sends the literal request through the client API. Each result
must refer to selected unchanged bytes, match its one-based source lines and
requested scope, and have a finite score. Empty results are a failed navigation
check. Errors do not rewrite, install, reset or claim to repair an index.
Rebuild a stale corpus explicitly; after a diagnosed search failure, use bounded
`rg --files` / `rg -l` and exact reads to continue correctness work.

## Verified Windows CLI issue

The stock CLI passes Windows `sys.argv` through Click's default wildcard
expansion. A literal `--path included/improved/skills/genotoxic-current/**`
becomes a directory name with backslashes; remaining expanded filenames become
query words. [Actual dispatch controls](../artifacts/research/2026-10-07/cocoindex-windows-literal-path-dispatch-controls.json)
verify both changes and show that explicit argument lists preserve the request.
The client API also preserves it, as verified against actual source spans.
No upstream provider file was edited.

Earlier receipts retain empty CLI results. Three initially mislabeled
`client-repeat` blocks also ran the CLI because the probe used
`startswith('cli')`; the dispatch receipt corrects those labels. The corrected
CLI-versus-client receipt records successful client retrieval alongside failing
CLI filtering. An owned daemon restart did not repair CLI filtering. The
documented cause is argument expansion, not a damaged index or model-quality
result. Similarity scores remain uncalibrated routing hints.

The final adapter adds explicit rejection of boolean counts/coordinates/scores
and malformed hit objects. Twenty-one focused controls and the 593-test suite
pass. The v7 receipt preserves the earlier adapter state; v8 binds the final
adapter source. Exact probe/refresh reproducers are retained alongside their
receipts. They require the named ignored provider/model/source inputs and fresh
output paths; they are evidence recipes, not standalone installers or model
benchmark runners.

[Ten final runtime controls](../artifacts/research/2026-10-07/cocoindex-adapter-v8-runtime-controls.json)
verify three literal scoped queries and all nine returned passages against the
current provider, corpus digest and exact source. The tools query also returns
general infrastructure text; this demonstrates why verified source identity
must not be confused with independently measured relevance or task usefulness.
