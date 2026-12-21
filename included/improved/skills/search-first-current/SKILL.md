---
name: search-first-current
description: Decide whether to reuse, adapt or implement code before adding a helper, integration or dependency. Trace existing behavior across callers, tests and installed versions.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Find what already works

Start with the behavior the caller needs. Pick a normal input and a case
that would rule out a superficially similar implementation. Include the
required error behavior, side effects or performance limit when relevant.
For a known local fix, skip a general dependency survey.

## Locate the active implementation

Follow repository instructions and use required discovery tools. For an
exact symbol, search the affected module, its public callers and nearby
tests. Try a stable error string, configuration key or serialized field
when names differ. Trace one real call through aliases, adapters or feature
flags. Check the build inputs before editing generated output.

For Git repositories, choose the source view deliberately. Replace the
literal and path in these examples. Run from the repository root.

```sh
git grep -n -F -e 'client.send' -- src
git grep -n -F -e 'client.send' --cached -- src
git grep -n -F -e 'client.send' HEAD -- src
```

The first reads tracked working files, the second the staged version and
the third the named revision. Use `--untracked` on an appropriate narrow
path when new files matter. Ignored files, inactive dependencies and
separate repositories may still be outside that scope. Check command
errors separately from zero matches. Verify exact hits against live code.

## Make the choice

Run the candidate through the caller on both inputs. A helper might
produce the right result but also retry an operation the caller already
retries. Count actual calls on a transient failure before adopting it.

- Reuse the implementation if it meets the contract on the supported
  versions and the project can depend on it.
- Adapt at one boundary when a small, testable difference remains. Keep
  ownership of retries, cleanup and error translation explicit.
- If no local option fits, check the standard library and already installed
  dependencies. For a new dependency, verify the exact version, supported
  platforms, license, maintenance and installation cost using primary
  sources. Follow repository approval and dependency policies.
- Implement the missing behavior locally when that is the simpler
  supported choice. Keep the distinguishing case as a regression test.

Report the chosen path and the evidence that settled it. If access or a
missing runtime limited the search, state what remains unverified.
