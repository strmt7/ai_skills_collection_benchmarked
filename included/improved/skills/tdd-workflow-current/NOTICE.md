# Attribution and modifications

Adapted from the MIT-licensed [tdd-workflow](https://github.com/affaan-m/ECC/blob/c05b2d6614f62f6db0047669aa4eefb223d478f9/.agents/skills/tdd-workflow/SKILL.md). The exact original is retained in `provenance/original-SKILL.md`.

This experimental revision asks for the same observed failing and passing check,
distinguishes runner and compiler diagnostics, and preserves risk-based regressions
and cleanup. Independent agent-effectiveness evidence is pending.

The 26 December 2026 revision separates writing tests for existing behavior
from changing production code. It explains how to verify the real component
and distinguish an ineffective assertion from an input that misses the fault.

The 27 December 2026 revision traces the test body through its real
dependency to the assertion. It distinguishes a missed call, an input
that hides a defect and an assertion that ignores the changed result.

The 27 December 2026 update distinguishes what can be assessed from
source alone and what requires execution. The optional library filter
uses the procedures in `references/actions.json`. A separate repair procedure
covers an existing failing case when tests must stay unchanged. It asks
the agent to reconcile the reported example with prior behavior.

The 27 December 2026 follow-up separates failure reproduction, regression
checks and the decision to keep a candidate, including fixed test suites.

The 28 December 2026 revision connects each declared procedure to its
permitted edits and the evidence required before reporting a repair.
