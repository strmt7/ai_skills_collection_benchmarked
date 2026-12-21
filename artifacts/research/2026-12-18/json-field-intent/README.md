# Preserve field intent during JSON decoding

The FastAPI books example previously stored the last occurrence of a repeated
field. A rating sent as `NaN`, `Infinity`, `-Infinity` or `1e400` reached an
error path that returned 500. The updated route rejects these inputs with
400 before any write. JSON syntax errors still return 422. Zero, null and
text containing JSON-like punctuation survive a subsequent read.

[RFC 8259 §4](https://www.rfc-editor.org/rfc/rfc8259.html#section-4)
recommends unique object names. Rejecting repetitions is the example's API
policy. The decoder compares names after unescaping. [Section 6](https://www.rfc-editor.org/rfc/rfc8259.html#section-6)
excludes nonfinite number literals. The exponent in `1e400` is legal JSON,
but its magnitude exceeds the example's finite floating-point range.

The Pydantic interval example now provides a byte-oriented entrypoint. The
earlier comparison used ordinary JSON decoding before calling the mapping
function. Once the decoder discarded the first value, the original model
could no longer detect a duplicate. The mapping entrypoint remains available
for callers that already enforce the wire contract.

## Replay

Follow the [isolated setup](../../2026-12-15/partial-update-contracts/REPRODUCE.md)
for each pinned Python version. From the repository root run

```text
python -I -B artifacts/research/2026-12-18/json-field-intent/check_json.py
python -I -B artifacts/research/2026-12-17/partial-update-formats/check_formats.py
python -I -B artifacts/research/2026-12-15/partial-update-contracts/verify.py
```

Set `EXAMPLE_ROOT` to an extracted package's `included/improved/skills` directory
for distribution checks. Use `--observe` on the first command to record a prior
implementation without demanding the revised behavior. HTTP measurements are
pairs of status and whether a fresh read matches the original state. A successful
write should change that state. The interval measurement records the resulting
lower bound or a rejection. [Version matrix](matrix.json)

The app uses an in-memory shelf. No external service, database, or model
participated. The results describe these examples only.
