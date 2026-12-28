---
name: pydantic-partial-updates
description: Design or debug Pydantic v2 partial updates when omitted keys, explicit nulls, aliases or defaults change stored values. Use for validating PATCH payloads and merged model invariants. For HTTP routing or response status issues, inspect the web framework separately.
compatibility: Inspect the Pydantic v2 models and caller tests. Adding tests requires permission to write them. Verify persistence only in an isolated test store with the project's dependencies.
license: MIT
---

# Preserve intent in Pydantic updates

Trace one failing payload from the wire through the update object to the value read back. Check the installed Pydantic version, the published schema and the existing client's spelling of each key. Determine whether the caller is replacing the resource or changing individual fields.

## Choose the check

- **Trace an update** (`trace-update`). Read a caller test and the model
  definitions. Follow a single field through input, supplied keys, merge,
  validation and storage. Mark the first step where two requests that
  should have different effects become indistinguishable.
- **Test the merge** (`test-merge`). If you may add tests, start each case
  from the same nondefault record. Compare omission with an explicit
  reset. Include null when the contract allows it. Assert the complete
  reloaded state, including a neighboring field the request never named.
- **Verify an update** (`verify-update`). Run the relevant project tests.
  For persistence claims, use an isolated test store. Read through a fresh
  model instance after the transaction ends. On rejection check both the
  stored values and the revision when the store has one.

Keep predictions, written tests and observed outcomes separate. If the
runner exercises only model validation, leave persistence unverified.

## Specify the difference between absent and empty

For each writable field, decide what omission, null and a supplied default mean. Record the expected result against a nondefault starting value.

| Input for a field | Example policy for a partial update |
| --- | --- |
| Missing | Keep the prior value. |
| Explicit null | Clear a nullable label. Reject null for a required index. |
| Zero, false or empty string | Store it when the field constraints permit it. |
| Two spellings for one key | Reject ambiguity before merging. |

A complete model can require a key and still accept null. In Pydantic v2, `label: str | None` does exactly that. Adding `= None` also permits omission. A constraint such as `Field(ge=0)` alone supplies no default.

## Check what the input can express

Write a small table before choosing a model. In the interval example these are ordinary field updates. The complete model always contains a label.

| Incoming JSON | Expected result |
| --- | --- |
| `{}` | Keep every value. |
| `{"label": null}` | Keep the label key and set its value to null. |
| `{"enabled": true}` | Restore the default even when the previous value was false. |
| `{"enabled": null}` | Reject the update without clearing other fields. |
| `null` | Reject the document. An omitted key and an absent object are different cases. |

Check the media type before constructing an update model. [JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html) removes object members on null and replaces arrays as a whole. A flat dictionary update cannot implement those semantics. If the interface supports deletion, validate the resulting resource after applying the format's rules.

## Identify where information is lost

A mapping can retain two aliases but cannot retain two occurrences of the same key. [JSON object names](https://www.rfc-editor.org/rfc/rfc8259.html#section-4) can be equal after unescaping. If duplicates must fail, check the original bytes on every read path. The example uses one decoder for complete records (`load_json`) and partial updates (`apply_json`). Only use `apply_patch` for a mapping whose decoder already enforced the policy.

For a reproducible test, send `{"firstIndex":99,"first\u0049ndex":1}` as raw bytes. The example rejects the document even though keeping only the final value would produce a valid interval. Test distinct aliases separately against the input model. Preserve the existing decoder's handling of dates and other typed values when choosing between JSON and Python validation.

Check the representation that the next reader will use. A Python string containing an unpaired surrogate can pass a strict string type check and fail JSON serialization. The example validates the stored label for UTF-8 output on both input paths. Test an escaped surrogate pair, an unpaired surrogate and a literal backslash followed by text. Preserve valid characters exactly.

Check numeric round trips through the actual reader. A client using JavaScript
`Number` can turn `9007199254740993` into `9007199254740992`. This example
accepts indexes from zero through `2**53 - 1` on both full and partial input.
Check the maximum in both schemas and test one value beyond it. If an existing
API needs wider integers, agree on a lossless representation with its clients
before changing the wire format or narrowing the accepted range.

## Make the update atomic

1. Give the input its own set of writable fields. Match the application's coercion and unknown-key policy. A `TypedDict` with `total=False` and a `TypeAdapter` lets callers omit a non-nullable key without inventing a sentinel value.
2. Extract only supplied keys. With a `BaseModel` patch use `model_dump(exclude_unset=True)` before mutating the model. Filtering by default or by null loses explicit resets. Normalize aliases once and use one internal spelling for the merge.
3. Apply all changes to a candidate. For flat scalar state a shallow mapping update suffices. For nested objects, lists or deletion markers, specify replacement and merge rules first. Reconstruct validation input explicitly if serializers, computed fields or excluded fields make a dump lossy.
4. Validate the complete candidate mapping with `model_validate` before writing. `model_copy(update=...)` trusts the update. A valid new lower bound can still exceed the stored upper bound. If state can change concurrently, commit against the version read and handle a conflict using the store's contract.

## Keep a validated result valid

Check whether callers can later assign or delete fields. The example freezes
its scalar snapshot and returns a new interval for each update. This lets
both bounds move together without exposing an invalid intermediate state.
Freezing is shallow. For mutable containers, also test mutations through
references retained by the caller. Preserve the existing mutation contract
when adapting this pattern to another application.

Check field presence as well as field values. In the tested version,
editing the set returned by a standard model's `model_fields_set` can
change what a later sparse dump includes, even when the model is frozen.
For example, removing `enabled` from that set can turn a stored false into
the default true on reload. Copy the set before filtering it. The interval
example returns a detached set so callers can select fields safely.

## Match serialized output to the public contract

Decide whether storage must remember which fields were supplied. Start with
an interval that omits `enabled`. After an empty patch or a label change,
`enabled` should still be absent from `model_fields_set`. After an explicit
`{"enabled": true}`, it should stay present through later updates, even
though the value equals the default.

The example omits unset fields from the merge input because its only default
is a fixed boolean. Use `model_dump_json(exclude_unset=True)` for a sparse
record that must preserve this distinction on reload. A full response includes
`enabled` either way. Reloading that response makes the field explicit.
If defaults can change or a factory generates a value, persist the resolved
value and track presence separately so a later read cannot generate new state.

Compare three schemas. The patch can omit any field. A complete input must supply both indexes and the nullable label. The full response always includes `enabled`, even when the input omitted it. Inspect the response with `Bounds.model_json_schema(mode="serialization")`. Using the validation schema for both directions loses this distinction.

The example emits camelCase by default. Use `model_dump(by_alias=False)` for the internal merge. If callers already depend on Python names, set aliases at the wire boundary instead of changing their default. Check actual output after framework serialization, especially if it excludes unset fields, defaults or nulls.

## Decide when to write

For sparse storage, compare both the validated values and the supplied
fields. A model that omits `enabled` can compare equal to one that
explicitly sets it to true. A value-only comparison loses that reset.

The example's `replacement_json(current, document)` raises on an invalid
update, returns `None` if storage is unchanged and otherwise returns
replacement bytes. Send `{"enabled":true}` to a record with no `enabled`
key. Save the returned bytes and reload them. The same request should
now return `None`. A patch that clears the label still produces bytes
when the old label was a string.

This comparison works for the flat scalar model shown here. For nested
updates, check presence at each changed level or compare the complete
storage representations. A parent field set cannot describe which child
fields were supplied.

## Protect concurrent changes

Validation alone cannot prevent a lost update. If two writers read the
same interval, one can save a new label and the other can silently restore
the old label while updating an index. Carry the revision from the read
through the final write. Never reuse revisions for the same key, even
after deletion.

The SQLite example uses this table and stores sparse JSON as UTF-8 bytes.

```sql
CREATE TABLE intervals (
    id TEXT PRIMARY KEY NOT NULL,
    revision INTEGER NOT NULL CHECK (typeof(revision) = 'integer' AND revision >= 0),
    body BLOB NOT NULL CHECK (typeof(body) = 'blob')
);
```

Call `patch_row(db, key, expected, document)` with a trusted key and the
integer revision supplied by the reader. A missing or stale revision raises
`RevisionConflict`, even for an empty patch. An unchanged patch returns the
revision observed at the read and takes no write lock. A changed patch
checks the revision again in the update. Commit the caller's transaction
before reporting success. On failure roll back and distinguish a database
error from a conflict. Reload and reconsider the patch before retrying.

Test two connections starting at the same revision. Let one clear the
label while the other prepares an index change. The stale write must fail.
Read the new revision and check that a deliberate retry keeps the label null.

## Verify the result

Run [the interval example](examples/bounds.py) with `python -I -B examples/bounds.py` from this directory. It uses Python 3.11+, Pydantic 2.14.4 and typing-extensions. It accepts camelCase on input and validates the merged state using Python names. The output retains the ending index while clearing the label and setting the starting index to zero.

Test a one-sided change that crosses the other bound, then change both bounds together to a valid new interval. Verify rejected writes leave stored data unchanged. Parse the default JSON output back into the complete model. Require the same values and public names, including explicit nulls and defaults.

See the [Pydantic BaseModel reference](https://pydantic.dev/docs/validation/latest/api/pydantic/base_model/) for validation and copy behavior.
