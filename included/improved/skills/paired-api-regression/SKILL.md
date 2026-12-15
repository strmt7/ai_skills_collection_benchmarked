---
name: paired-api-regression
description: Use when testing a feature with multiple routes, backends, flags or modes. Exercise each path against an independent public contract and catch empty or misrouted checks.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Testing a feature with multiple implementations

Read the repository instructions and `docs/agent-tools.md`. Apply Caveman for
every task, CocoIndex Code before broad navigation, and Crawl4AI for web
research. Keep the required execution evidence.

## Start with a concrete discrepancy

Reproduce the user's symptom through the public entry point. Trace how the
request selects an implementation. Write down which paths share a contract
and which differ intentionally. Include flags, region or tenant, response
status, public fields, ordering and side effects where relevant. Derive
expected values from a documented example or an independently checked
fixture. Two implementations can agree on the same error.

## Build the smallest discriminating test

1. Seed distinguishable values in two partitions. Include zero, null or an
   empty string when their meanings differ from absence. Require the exact
   expected rows in a populated case. Test a genuine empty response separately.
2. Run the same request through each affected path. Give each test a distinct
   name. Check what actually served it using a boundary observation such as
   a recorded adapter call or a value available only from that backend.
   A flag alone cannot establish which code ran.
3. Compare the public projection, including unwanted fields. For extensible
   schemas check only guaranteed fields and explicit exclusions. Sort only
   when order is irrelevant and preserve duplicate counts.
4. Force a dependency failure. Check the promised error or fallback, then
   verify that failed writes left no partial state. Use disposable resources
   with cleanup registered before mutation. Keep live services out of unit tests.

[Run the example](examples/paired.test.mjs) with
`node --test examples/paired.test.mjs` from this skill directory using
Node.js 24. It uses in-memory adapters and the built-in test runner. Replace
the adapters with calls through the project's real routing boundary. Keep
the expected data independent of production transformations.

## Prove the checks discriminate

In a disposable copy, break just one path, for example by dropping a
required nullable field. Identify which case fails and why. Restore it,
run both paths again and check adjacent consumers. Record the observed
route, comparison and remaining gaps. An adapter test leaves routing,
persistence, permissions and deployment behavior unverified until separately
exercised in a suitable environment.
