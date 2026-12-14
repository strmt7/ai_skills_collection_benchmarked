---
name: property-testing-current
description: Design, review, or debug property-based tests for parsers, codecs, normalization, numeric algorithms, collections, or controlled stateful workflows. Use when generated inputs and independent behavioral contracts can expose meaningful defects; preserve the project's existing library and runner.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  revision-status: experimental-unbenchmarked
---

# Test one contract at a time

Build a compact, runnable suite. Start with one behavior that matters to a
caller. Find a concrete input, the public call and an outcome you can establish
independently. Ask which plausible bug would change that outcome.

1. Establish the setup from project evidence. Verify the import path, public
   names, constructor arguments, input types and required state. Prefer small
   real objects and local data. Use the existing runner. Avoid guessing helper
   APIs, optional dependencies, installed datasets or fixtures.
2. Work through one example before writing its assertion. Compute the answer
   by hand or use an independent rule. Trace the actual path including defaults,
   conversions, side effects and result type. Resolve contradictions using the
   contract. Never mirror the implementation to calculate the expected value.
3. Vary one factor. Choose a boundary or a transformation whose effect follows
   from the contract. State preconditions and check a specific consequence,
   such as conservation of a total under repartitioning. Pair a general property
   with a concrete example that would reject an always-empty or identity result.
   Use bounded generators when available or a short table of meaningful cases.
4. Exercise failure behavior only with a known invalid input and a documented
   outcome. Check the narrow exception or unchanged state. Never catch a test
   failure to make the test pass.

Finish each test before expanding. Use fresh state, deterministic inputs and
the project’s comparison conventions. Run the tests when possible. Otherwise
mentally execute the entire file from imports through discovery and each
assertion. Replace unsupported cases with ones you can justify. Stop when new
cases add no distinct behavior. Return the requested deliverable.
