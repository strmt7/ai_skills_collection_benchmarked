---
name: property-testing-current
description: Design, review, or debug property-based tests for parsers, codecs, normalization, numeric algorithms, collections, or controlled stateful workflows. Use when generated inputs and independent behavioral contracts can expose meaningful defects; preserve the project's existing library and runner.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  revision-status: experimental-unbenchmarked
---

# Repair a test without weakening what it checks

Treat the draft as a set of claims. For each distinct behavior, identify a
small legal input, its required preconditions and an independently supported
outcome. Keep a passing example and an example that would catch a plausible
mistake. A valid regression can expose a production defect.

1. Restore a complete, importable file. Verify the public entry point and
   the fixture types before debugging values. Trace the first failure to the
   earliest incorrect assumption. Check other tests that use the same setup.
2. For a wrong value, calculate one simple case from the documented rule.
   Check dimensions, units, ordering, defaults and state transitions. Preserve
   a failing assertion when the contract supports it. For an exception, verify
   the precise input and the point where it should be raised.
3. Preserve the behavior checked by each valid case. Consolidate repetitive
   examples into small tables when useful. Keep separate cases for different
   outcomes. Use independent expected values. Avoid reflecting observed output
   back into expectations, disabling cases or catching assertion failures.
4. Save space for the entire file. Finish the current case before adding
   another. Verify the file as a unit with fresh state, from collection through
   teardown. If you have only an earlier run, reason through every edit and
   keep its verification status clear. Respect the requested response format.
