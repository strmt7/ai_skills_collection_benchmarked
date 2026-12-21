# Check a local stock server

Use a fresh writable copy of this directory. The checked environment used
Node.js 26.13.1 and npm 12.2.3 on Windows and Linux x64. Dependency setup
needs access to the npm registry or a populated cache. The test itself uses
a local child process and a fixed in-memory catalog.

```sh
npm ci --ignore-scripts --strict-peer-deps --engine-strict --no-audit --no-fund
npm ls --all
node node_modules/typescript/bin/tsc --project tsconfig.json
node check.mts
```

Stop on the first failure. The type check emits no JavaScript. Node runs
the TypeScript directly. Expect `Stock server checks passed` and exit
status zero from the last command.

[Server registration](server.mts) defines the tool, resource and prompt.
[The entrypoint](stdio.mts) connects them to stdio. [The client](check.mts)
resolves the entrypoint relative to its own file and uses the running Node
executable. Launching the entrypoint alone will wait for protocol input.

| Request | Expected result |
| --- | --- |
| Read `stock://catalog` | JSON listing `book` and `pencil` |
| Render `count_report` for `book` | One user message asking for the stock count |
| Look up `book` or `pencil` | Zero or twelve units respectively, in both response formats |
| Look up `paper` | Tool error with the message `Unknown SKU` |
| Omit the SKU, send a number, use uppercase or supply an extra field | Tool error without structured stock data |

To check that the client detects a regression, change `units === undefined`
to `!units` in a disposable copy of the server. Run `node check.mts` again.
It should fail because a known item with zero units has become indistinguishable
from a missing item. Restore the original and confirm the client passes.
