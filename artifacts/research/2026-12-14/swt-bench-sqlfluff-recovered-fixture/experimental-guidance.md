# Regression test design

Identify the observable behavior, one input that distinguishes it from the reported defect, and the expected outcome from the issue or public contract. Use an existing focused test or fixture as a model for runner setup, naming, and cleanup.

Add the smallest test that reaches the failing behavior through a supported entry point. Assert the exact relevant outcome or invariant. Include one ordinary control when it helps distinguish the defect from a broken fixture. Keep dependencies, configuration, and unrelated inputs stable.

Run the new case on the starting revision. Confirm that it was collected, reached the intended behavior, and failed at the expected assertion or exception check. Resolve import, fixture, runner, and unrelated failures before treating the test as a reproduction. A skipped case provides no such evidence.

For a test-only request, preserve production code and report the observed result. When a repair is part of the task, run the same case unchanged after the repair and then run the nearest existing tests. Report any phase you could not verify.
