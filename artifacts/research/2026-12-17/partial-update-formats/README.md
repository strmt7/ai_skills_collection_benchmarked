# Partial update formats

Use [the router guide](../../../../included/improved/skills/fastapi-router-contracts/SKILL.md) when a request changes the wrong fields. Use [the model guide](../../../../included/improved/skills/pydantic-partial-updates/SKILL.md) when an omitted field, an explicit reset or a cross-field constraint changes the result.

The books example publishes one PATCH document type, `application/json`. A note set to null remains a member of its response. [JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html) gives null a removal meaning. Choosing a decoder based only on the JSON suffix allowed the wrong format to change stored state. [FastAPI's update guide](https://fastapi.tiangolo.com/tutorial/body-updates/) describes retaining the supplied fields with `exclude_unset`. That step follows format selection.

The earlier example returned 200 and saved changes sent as Merge Patch. It also accepted a pair of conflicting content types. The updated router checks the header before body parsing and documents 415. An invalid document sent in the supported format still receives 422. Empty changes, false, zero, restored defaults and explicit nulls remain distinct. The Pydantic example already handled these cases correctly. Its guide now explains how to preserve those differences.

## Reproduce the checks

Use the [isolated installation procedure](../../2026-12-15/partial-update-contracts/REPRODUCE.md) and its hash-locked dependencies. From the repository root, run both commands with the selected environment.

```text
python -I -B artifacts/research/2026-12-17/partial-update-formats/check_formats.py
python -I -B artifacts/research/2026-12-15/partial-update-contracts/verify.py
```

To test an extracted package set `EXAMPLE_ROOT` to its `included/improved/skills` directory. Run against both archive layouts. The six new checks exercise status codes, schema, stored values, conflicting headers and complete interval validation. The earlier verifier replays nine checks, four individual faults and a clean rerun. [Results by Python version](matrix.json) count repeated checks separately from distinct contracts.

These are local examples. The tests do not establish deployment behavior, the concurrency guarantees of a remote store or improvement in an agent's performance. Earlier discovery and activation results apply to the earlier archives.
