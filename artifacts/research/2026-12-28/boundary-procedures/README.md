# Procedure checks for routing and request handling

Two maintained guides now distinguish inspecting a contract, supplying
tests and running existing tests. The API guide separates mutation runs.
The JavaScript and TypeScript guide separates edits to production code.

## Check the examples

From the checkout root with Node.js 24, run

```sh
node --test included/improved/skills/paired-api-regression/examples/paired.test.mjs
```

All nine cases ran on Windows and Linux. The earlier seven tests called
adapters directly. A selector that always chose the fixture went untested.
The new cases use the selector and check which reads took place. One
changes the returned row without changing the request. This catches an
implementation that performs the right read but discards its result.
[Recorded controls](review.json) include twelve deliberately broken copies.
These are in-memory examples. Replace the selector with your real boundary
before drawing conclusions about your application.

For the request checks, use the [isolated frontend dependencies](../../../../benchmarks/component-controls/frontend/README.md).
Start in the checkout root with that Node runtime on the path. Set
`$deps` to the provisioned dependency directory. Use a new directory for
each revision. The test substitutes local responses and makes no HTTP calls.

```powershell
$probe = Join-Path $deps 'request-probe'
New-Item -ItemType Directory -Path $probe -ErrorAction Stop | Out-Null
Copy-Item included/improved/skills/coding-standards-current/references/contracts.ts $probe
Copy-Item artifacts/research/2026-12-28/boundary-procedures/requests.mjs $probe
Push-Location $probe
try {
    node ../node_modules/typescript/bin/tsc --ignoreConfig --strict `
      --exactOptionalPropertyTypes --noUncheckedIndexedAccess `
      --target ES2022 --module node16 --lib ES2022,DOM --outDir out contracts.ts
    if ($LASTEXITCODE) { throw 'Compilation failed' }
    node --test requests.mjs
    if ($LASTEXITCODE) { throw 'Request checks failed' }
} finally {
    Pop-Location
}
```

The [previous example](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/9da302d6a03a8f387ce70ef01a07bbbb933e20e9/included/improved/skills/coding-standards-current/references/contracts.ts)
passed an explicit undefined signal. TypeScript rejected that property
under [exact optional property checking](https://www.typescriptlang.org/tsconfig/exactOptionalPropertyTypes.html).
Separately testing the emitted JavaScript reproduced one failure in six
cases. The revision omits the property when no signal is provided.
It compiled and passed six cases on Node 24.24.0 and 26.15.1 with
TypeScript 7.1.2 and Zod 4.6.7.

## What changed for discovery?

The four actions in the [earlier replay](../installed-task-batches/README.md)
now admit at least one procedure for 11 of 130 guides, up from nine.
The offered guide or abstention stayed the same on all 180 development
queries, including four offers across 80 coding prompts. No model ran.

In separate wording checks, a topic requirement removed two unrelated
suggestions. It still matched a negated feature flag and missed an
implicit comparison. Confirm relevance before acting. These observations
cannot establish a model improvement or a rate of correct recommendations.
