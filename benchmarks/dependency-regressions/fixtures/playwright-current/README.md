# Check a Playwright installation

Copy this fixture directory to a new temporary workspace. Run
`npm ci --ignore-scripts` there using Node.js 26.15.1 and npm 12.2.3.
The lock pins Playwright Test 1.66.1, TypeScript 7.1.2 and Node types
26.6.12. The compiler check needs no browser. From the repository root,
run the following command with the path to your copy and a new output file.

```text
node benchmarks/dependency-regressions/playwright_type_controls.mjs --package-root <workspace> --output <new-receipt.json>
```

The negative fixture must produce exactly the two expected diagnostics
at the right source positions. TypeScript 7.1.2 returns 2 here. The
positive fixture must return 0 without diagnostics or emitted files.
The Playwright CLI must reject the unsupported flag. A timeout or
infrastructure error fails the check. See the [version comparison](../../../../artifacts/research/2026-12-29/test-evidence/README.md).

## Check the search example in Chromium

Use the matching Playwright Chromium headless shell. If needed, set
`PLAYWRIGHT_BROWSERS_PATH` to an isolated cache and run
`node node_modules/@playwright/test/cli.js install chromium --only-shell`
in your copy. Keep the same cache for execution.

1. Copy the TypeScript example from the [browser guide](../../../../included/improved/skills/e2e-testing-current/SKILL.md)
   to `search.spec.ts` in your copy. Add `import './search-fixture'` at the
   top. The fixture intercepts requests and blocks service workers.
2. Save this configuration as `journey.config.cjs` next to it.

```js
module.exports = {
  testMatch: '**/search.spec.ts',
  workers: 1, retries: 0, timeout: 10000, expect: { timeout: 1600 },
  projects: ['replace', 'already', 'hidden', 'stale', 'duplicate', 'http'].map(name => ({ name })),
}
```

3. Run `node node_modules/@playwright/test/cli.js test --config journey.config.cjs`.
   Expect exit 1. Only `replace` should pass. Check each failure against
   the [observed outcomes](../../../../artifacts/research/2026-12-29/test-evidence/README.md).
   A setup failure or a missing project invalidates the run.

For the separate event-order checks use
`playwright_wait_controls.mjs --package-root <workspace> --browser-cache <cache> --output <new-receipt.json>`
with Node from the driver directory. These checks cover fixture behavior.
They do not measure an agent.

The fixtures are maintained by this project. Installed Playwright, TypeScript
and Node type dependencies retain their own licenses and notices; the lockfile
records their complete resolved graph and integrity values.
