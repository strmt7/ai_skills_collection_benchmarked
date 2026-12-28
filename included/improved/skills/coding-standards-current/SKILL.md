---
name: coding-standards-current
description: Review TypeScript and JavaScript changes for runtime type checks, shared state mutation, optional properties, cancellation and error handling. Use when the change crosses an ownership or failure boundary.
license: MIT
---

# Review a JavaScript or TypeScript change

Use the project's instructions, dependency versions, compiler settings and
test runner. This experimental adaptation preserves the locked source in
`provenance/`. The [procedure list](references/actions.json) separates reading,
editing, supplying tests and running them. Use only permitted steps.

## Trace one boundary

For `trace-contract`, follow an input through a caller, the changed code
and a consumer. Inspect existing tests. Identify who owns the value, which
outcomes callers can distinguish and how the change could break them.
Report the relevant code and a concrete counterexample or an unresolved
question. Inspection alone cannot confirm runtime behavior.

## Preserve callers' expectations

For `change-contract`, make the smallest change that preserves the agreed
behavior. Match the project's architecture. Add an abstraction only when
it isolates a demonstrated policy or repeated operation.

- Treat incoming JSON as `unknown`. A generic type or `as T` cannot validate
  it. Narrow with a runtime check or the project's schema library before
  accessing fields. Keep transport, validation and programming failures
  distinct. Preserve a public result type when consumers depend on it.
- Distinguish an absent key from a present key with value `undefined`.
  Spreading a supplied key can overwrite a default. With TypeScript's
  `exactOptionalPropertyTypes`, omit an optional property unless its value
  satisfies the declared type. Avoid truthiness checks that lose zero or false.
- Copy shared arrays before sorting. A shallow copy still shares the
  elements. Replace a changed child as well when the caller owns it.
  Mutating a fresh private array is fine. Use a functional state update
  when the next value depends on previous state.
- Check HTTP status before interpreting a success body. Forward the
  caller's cancellation signal. Preserve the original failure or attach
  it as `cause` when adding context. Log once, excluding private bodies.
  `Promise.all` rejects without stopping sibling operations. Arrange
  cancellation or settlement when work must finish before cleanup.

Use [contracts.ts](references/contracts.ts) for sorting, request options
and Zod 4's `error.issues`. Its returned JSON still needs validation.
Keep the existing schema library in projects that use something else.

## Discriminate success from a false pass

For `test-contract`, supply a focused case that would fail on the suspected
defect. Freeze a shared input, compare missing and explicitly supplied
options, or simulate a rejected request. For cancellation, check the
signal reaches the operation and the original rejection reaches its caller.
Do not claim a draft passed.

For `verify-contract`, run the project's applicable checks and inspect
the actual cases executed. Separate type-check results from runtime
outcomes. Report remaining gaps, including unavailable compiler checks,
untested dependencies and behavior outside the changed boundary.
