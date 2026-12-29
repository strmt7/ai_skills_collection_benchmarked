This experimental overlay adapts the `skills/webapp-testing` package from
`anthropics/skills`, licensed under the Apache License, Version 2.0.
Copyright 2026 Anthropic, PBC.

The package retains the pinned license text in `LICENSE` with a final
line feed and the original entrypoint in `provenance/original-SKILL.md`.
The overlay adds server lifecycle guidance, a Playwright configuration,
a standalone health check and an automatic per-test fixture. The source-locked
package continues to hold the original helper and examples.

The included example and its independent controls have their own source
bindings. The overlay's agent-effectiveness status is unbenchmarked.

On 29 December 2026 the overlay separated plan review and test authoring
from execution and added checks for writes before setup and stale UI state.
