# Controlled nodes and request ordering

The pinned React Flow component and type template use value imports for types. With verbatim module syntax enabled, the compiler reported four TS1484 diagnostics. The original store accepts an unknown item, then assumes an ID during removal. Removing after adding null threw TypeError. After replacing the example's empty fetch placeholder with a controlled promise, older requests could overwrite newer data or repopulate a reset store.

The maintained examples address these integration failures. The store has a latest-load policy for one replaceable list. The node component uses React Flow's own controlled update path. Neither requires the other. The controls exercise local contracts. They do not measure model performance, data persistence, application styling or production network behavior.

## Replay outside the checkout

Copy the scripts and both npm input files from this directory into an empty working directory. Rename npm-input.json to package.json and npm-lock.json to package-lock.json. Use Node 24.22.3 and npm 11.19.1. Install with `npm ci --ignore-scripts --no-audit --no-fund`. The two TypeScript examples require DOM libraries. Use a separate Playwright Python environment with Chromium for the browser check.

1. Run `node baseline.mjs <source>` where the argument is the absolute directory containing the mirrored react-flow-node-ts and zustand-store-ts folders. The script substitutes names, adapts host import paths, supplies typed host declarations and exercises a deferred loader. It prints the final stale ID, the revived item count and the removal error.
2. Copy TaskNode.tsx and tasks.ts from the maintained examples into the working directory. Run the compiler on each input group using the command below. Replace the final two filenames with `prior/node.tsx prior/tasks.ts prior/loading.ts` to reproduce the original diagnostics.
3. Run `node check.mjs`, then `python -I -B browser.py`. The first checks the store and builds a local canvas. The second opens the canvas offline, changes a title and drags across the input. No server is required.

```text
node node_modules/typescript/bin/tsc --ignoreConfig --strict --noEmit --module esnext --moduleResolution bundler --target es2022 --jsx react-jsx --verbatimModuleSyntax --noUnusedLocals --noUnusedParameters TaskNode.tsx tasks.ts
```
