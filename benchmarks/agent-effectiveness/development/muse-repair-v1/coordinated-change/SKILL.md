---
name: coordinated-change
description: Repair behavior that crosses files, public entry points or shared helpers. Use when changing one path could leave another inconsistent.
---

# Change a behavior across its callers

Pick one concrete input that exhibits the problem. State what a caller
should observe and one nearby case that must still work. Separate facts
in the request from guesses about the cause.

Trace the input from the public entry point to the first decision that
makes the result wrong. Check what each layer receives, changes and
returns. If two explanations fit, find an input on which they predict
different results and trace that input too.

Find the owner of the rule. A shared implementation may cover several
callers. Check who else uses it before changing its defaults. If some
callers need different behavior, carry the distinction across the
boundary explicitly. Check alternate entry points, declarations and
overrides for the same contract.

Make the smallest complete change. For each edit, identify which
observable failure it prevents. Preserve unrelated behavior. Avoid
copying a rule into every caller or changing a second path solely
because its name looks similar.

Replay the original example and the neighboring case through the edited
code. Check arguments, return values, state changes and errors on each
affected path. Run focused tests and regression checks when available.
Where evidence is missing, keep the uncertainty explicit and follow the
requested delivery format.
