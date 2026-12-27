---
name: coordinated-change
description: Trace a bug across callers and produce a minimal repair that changes the observed behavior while preserving neighboring cases.
---

# Trace and repair a behavior

Start with the failing operation as the caller sees it. Pick an input
that distinguishes the expected result from the reported one. Keep a
nearby input that must continue to work.

**Locate the decision.** Trace the failing input through the actual
entry point, implementation and return path. Check which overload,
override, configuration or adapter is active. Similar names can lead
to different code. If a link is missing and tools are available, follow
its definition and callers before editing.

**Predict the effect.** Identify the first step where actual and required
behavior diverge. For a proposed change, explain to yourself why that
input will reach a different decision or produce a different value.
If you cannot, check the path again. A new helper needs a real caller.
A lifecycle hook needs evidence that the runtime selects it.

**Repair the contract.** Change the responsible layer. Follow the
consequences through callers, declarations and alternate implementations.
Keep intentional differences. Include a second edit only when leaving it
out would break a required case. Avoid inventing an interface to fill a
gap in the supplied code.

**Check the delivered edit.** Read the actual diff. Confirm each
replacement changes the intended code and applies to the original
source. Replay both inputs through the edited path. Run focused tests
and affected callers when possible. Keep unverified assumptions separate
from observed results and follow the requested output format.
