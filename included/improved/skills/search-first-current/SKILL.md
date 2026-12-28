---
name: search-first-current
description: Trace callers and existing helpers before choosing whether to reuse, adapt or implement code. Use while source lookup is still available.
compatibility: Needs access to search and read project code. Running the caller also needs its environment and dependencies.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Find what already works

Use `trace-callers` to decide whether an existing implementation fits.
Return the call path, the contract it satisfies and the first mismatch
or uncertainty. Execution, test access and edits need separate permission.

Start with the behavior the caller needs. Pick a normal input and a case
that would rule out a superficially similar implementation. Include the
required error behavior, side effects or performance limit when relevant.
For a known local fix, skip a general dependency survey.

Before spending a limited lookup, identify the decision it can change.
If two helpers look alike, inspect where the caller interprets their
results and where each helper produces them. A matching name is not
evidence of a matching contract. If you have only excerpts, distinguish
what the excerpt proves from what still needs a definition or caller.
Do not invent an unseen helper or report that none exists.

## Locate the active implementation

Follow repository instructions and use required discovery tools. For an
exact symbol, search the affected module and its public callers. Include
nearby tests when permitted. When names differ, try a stable error
string, configuration key or serialized field. Trace one real call
through aliases, adapters or feature flags. Check the build inputs
before editing generated output.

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

When execution is permitted, run the candidate through the caller on
both inputs. Otherwise trace each branch against the visible code and
label the result untested when the output format permits. A helper might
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
