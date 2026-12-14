---
name: property-testing-current
description: Design, review, or debug property-based tests for parsers, codecs, normalization, numeric algorithms, collections, or controlled stateful workflows. Use when generated inputs and independent behavioral contracts can expose meaningful defects; preserve the project's existing library and runner.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  revision-status: experimental-unbenchmarked
---

# Properties that distinguish correct behavior

Read the relevant contract, implementation and existing tests. Choose properties
from external format rules, independently specified behavior or a simpler
reference model. State the valid domain and expected error behavior separately.
Use example tests for known regressions and exact format vectors alongside
generated tests. Do not add a dependency, inverse API or production refactor
solely to satisfy a testing template; make changes justified by the task.

## Establish one working case

Trace one public call from a nearby test through the installed API. Check the
import, argument types, result shape, units and side effects. Write a complete
test with a known answer. When execution is available, collect and run it
before varying the inputs. If setup fails, isolate the first failing call and
check the fixture against the contract. Keep valid failures visible.

## Check the oracle before increasing the budget

Ask which plausible wrong implementation each assertion rejects. Exercise
representative mutants or explicit wrong-outcome fixtures when valuable. An
independent simple expression can be a valid oracle even when it resembles the
implementation; comparing an expression with itself cannot constrain it.

Property strength depends on the contract. Roundtrips can hide defects shared
by both directions; add independently known encodings or an external decoder
when interoperability matters. Idempotence accepts constant output; add content
preservation or semantic examples. Sorting needs order and multiset preservation,
including duplicate counts. Do not rank every roundtrip above every invariant.

Check reference independence and supported input semantics. A reference can
share a bug, omit overflow or normalization rules, or disagree intentionally
with the target. Record those limits rather than scoring either implementation
as correct by default.

## Generate the relevant domain

Use direct constraints and compositional strategies for valid inputs; generate
invalid inputs separately for validation/error contracts. Reserve filtering or
assumptions for conditions difficult to construct directly. Keep health checks
enabled and report exhausted or unsatisfiable generation as failure, not a pass
or a low-priority warning.

Match numeric bounds, Unicode/surrogate rules, collection types, duplicate
semantics and size/depth limits to the contract. Use full-match regex generation
when the entire value must match. Include boundary and regression examples.
Avoid restricting inputs merely because they reproduce a real defect.

Generate relationships deliberately. Independent values can miss ties, shared
prefixes, overlapping intervals and repeated operations. Draw one value from
another when the property depends on their relationship. Keep unrelated draws
and explicit boundary cases too. Check which combinations actually ran before
raising the example count. See the [bounded search example](references/controls.md#bounded-search).

For controlled stateful systems, generate operation sequences against a small
independent model. Start the implementation and model afresh for every example.
Compare outcomes and observable state after each operation, including rejected
operations whose contract preserves state. Capture pre-state or earlier return
values when checking in-place APIs or snapshot guarantees. Isolate network,
filesystem and database effects in owned fixtures.

With Hypothesis and pytest, a function-scoped fixture is shared by the generated
examples of one test. Create mutable state inside each example or state machine
and keep fixture-lifetime health checks enabled.

## Reproduce and report

Pin library and runtime identities. Choose example counts, sequence lengths and
external time/resource bounds based on the actual workload. A seed controls
generation; it does not request more examples. Removing an example deadline
does not provide process-level protection against hangs.

Save minimized inputs or operation sequences as explicit regression cases.
Keep database entries, failure blobs, or seed and replay path with the original
test and library version. Use independent example stores for comparative runs.
A replay-only run with no applicable examples exercises zero generated cases.

Control clocks, randomness and shared state. Classify failures as implementation,
oracle/strategy, infrastructure or unresolved contract, with evidence. Investigate
flaky outcomes and honor supported platform contracts.

Run the entire submitted test file, including the original regressions. Confirm
that intended cases were collected and assertions ran. A passing subset can
hide broken imports, setup errors, skipped checks or failing examples. When
execution is unavailable, state which assumptions still need a run.

Report executed domain and budget, failed/skipped/not-run work, actual versions
and retained counterexamples. Scope conclusions to the explored inputs and
observed failures. See [qualified controls and replay guidance](references/controls.md).
