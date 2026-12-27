---
name: coordinated-change
description: Repair behavior that spans callers, shared helpers or state changes. Trace a failing example, check affected paths and deliver a verifiable edit.
---

# Trace a repair through the caller

Pick two concrete inputs from the contract. One should expose the defect.
Choose a nearby working input that a broad fix could break. Record what
the caller should observe for each. When possible, reproduce the failure
and confirm the working case before editing.

## Locate the first wrong decision

Follow the failing input into the implementation that actually runs.
Track the values at each handoff, including units, object identity and
side effects when relevant. Work backwards from the wrong output if the
forward path branches. Identify the first step that violates the contract.

If you can inspect more code, use the next lookup to resolve a specific
uncertainty. Read the enclosing function through its return paths. Check
the definition of a helper and one real caller to establish its contract.
A search hit in the right file can still show the wrong implementation.

## Challenge the change

Predict the value or state immediately before and after the edit for
both inputs. Discard a rewrite that leaves the failure unchanged. If a
new branch catches the working input, check what it would bypass.
Look for a later assignment, conversion or return that would undo the fix.

Reuse an existing operation only after checking its arguments, units,
return value and mutation behavior. If a required operation is missing,
implement it within scope or find a supported alternative. Follow the
same rule through related callers and alternate implementations.

## Verify the delivered edit

Match the edit against the original source. For exact replacements, copy
the shortest unique block of complete lines that contains the change.
Use a separate edit across a gap in the supplied text. Never reconstruct
a missing line from memory.

Inspect the resulting diff for unintended changes. Run the reproducer,
the working case and affected callers when possible. Check that the
expected tests ran. If execution is unavailable, trace the delivered code
again and keep predictions separate from observed results. Respect the
requested answer format.
