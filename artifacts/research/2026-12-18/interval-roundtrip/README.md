# Interval serialization and update checks

Use a fresh Python 3.11–3.14 environment and the same dependency versions
as the [router checks](../book-responses/README.md). From the repository root run

```text
python -m pip install --only-binary=:all: --require-hashes -r artifacts/research/2026-12-18/book-responses/requirements.lock
python -m pip check
python -I -B artifacts/research/2026-12-18/interval-roundtrip/check_interval.py included/improved/skills/pydantic-partial-updates/examples/bounds.py
```

The previous CLI explicitly requested aliases. Direct calls to the default
serializer emitted Python names that the same model rejected on input.
The serialization schema also marked the defaulted boolean as optional.
The maintained model now emits public names by default and marks all four
response fields as required. Callers needing internal names must request
`by_alias=False`. Input requirements are unchanged.

The replay checks three schemas and all 81 combinations of selected first
index, last index, label and boolean changes through two input paths. An
independent ordering check predicts whether the resulting interval is valid.
For accepted updates it checks default output, explicit internal names and
two round trips. It checks the original state after every attempt. Compare
the resulting counts with [observed.json](observed.json). These are local
example checks, with no external database or agent execution.
