---
name: docs-from-code-current
description: Write or repair a README, quickstart or API reference from source code. Trace public exports and routes to implementation and tests, verify runnable examples, and flag gaps when the repository and published interface disagree.
license: MIT
---

# Document a public interface from code

Start with the reader's task and the version they can actually install.
Identify the package, entry point and documentation owner. If a generated
page has a source template, change the template and use the project's
documented generator. Keep unrelated hand-written sections intact.

## Establish the public surface

1. Trace the installed entry point or public export to its definition. For
   routes, follow the mounted prefix, version, method and middleware. A local
   path or a function in a module alone does not establish a public API.
2. Check argument order, accepted values, defaults, required configuration,
   return shape, failures and side effects against callers and tests.
   For TypeScript, resolve package exports, re-exports, overloads and the
   declarations actually shipped. Distinguish types from runtime values.
3. Record gaps privately by symbol and revision. If tests, implementation
   and a released contract differ, describe which version exhibits which
   behavior. Mark unresolved differences. Do not silently choose one.
4. For a large surface, partition by public package or resource. Keep a
   checklist of documented, unchanged and unresolved entries. Identify
   files that failed to parse and conditional or generated exports.

Use an existing project index if it saves work. Check its revision and
confirm claims in source. The optional [Python declaration check](references/example.md)
reads one UTF-8 module without executing it. Neither tool proves reachability.

## Write for a first successful use

For a README, lead with what the project does, prerequisites, the smallest
working example and the observable result. Link to longer reference material.
For an API, group operations by reader goal. Show one realistic input, its
result and how to recover from a common failure. Explain units, limits and
destructive effects where they matter. Use fictional data and public links.
Keep machine paths, local logs, account details and private notes out of docs.

## Verify the published view

Run the exact instructions in a clean, authorized environment against the
intended package version. Check the expected result and one failure case.
Validate links, anchors and rendering with the project's checks. Inspect the
diff for stale sections, duplicate headings and generated churn. If a step
requires live services or permission you lack, state what remains untested.
Report the affected pages, checks and omissions. Keep publication separate.
