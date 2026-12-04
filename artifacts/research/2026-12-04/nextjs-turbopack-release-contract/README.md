# Reproduce the Next.js 16.5.0 controls

Use Node.js 26.13.1 on Linux and start in this evidence directory. The fixture
source archive records each UTF-8 input and its digest. The npm lock records the
registry locations and integrity values, including the native SWC variants.
[Fixture sources](fixture-sources.json) · [npm lock](fixture-package-lock.json) · [Measured results](controls.json)

```bash
fixture=$(mktemp -d)
python3 - "$fixture" <<'PY'
import hashlib
import json
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1])
files = json.loads(Path('fixture-sources.json').read_bytes())['files']
assert files.keys() == {'package.json', 'next.config.js', 'app/layout.js', 'app/page.js'}
for name, record in files.items():
    data = record['utf8'].encode('utf-8')
    assert hashlib.sha256(data).hexdigest() == record['sha256']
    output = root / name
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_bytes(data)
shutil.copyfile('fixture-package-lock.json', root / 'package-lock.json')
PY
cd "$fixture"
npm ci --ignore-scripts --no-audit --no-fund
export NEXT_TELEMETRY_DISABLED=1
```

Allow the package fetch during setup. Use an isolated build environment with
networking disabled for the remaining commands. Keep the fixture directory
isolated from the application's checkout.

```bash
npm exec --offline -- next build
npm exec --offline -- next build --turbopack
FIXTURE_CACHE=disabled FIXTURE_DIST=.next-no-cache npm exec --offline -- next build --turbopack
FIXTURE_DIST=.next-webpack npm exec --offline -- next build --webpack
FIXTURE_DIST=.next-analysis npm exec --offline -- next analyze --output --snapshot baseline
```

Inspect the rendered `/` page in each build and the cache paths in each
configured output directory. With default caching, inspect
`.next/cache/turbopack`. The analysis files are under
`.next-analysis/diagnostics/analyze`.

For the development control, start `next dev --hostname 127.0.0.1 --port 0`
with `FIXTURE_DIST=.next-dev-default` and request its reported loopback URL.
Stop the process after the expected page renders. To repeat with fixed agent
instructions, place a fixture `AGENTS.md` in the same temporary project, record
its digest and start with `FIXTURE_AGENT_RULES=preserve` and
`FIXTURE_DIST=.next-dev-preserve`. Compare the instructions digest after the
second request and stop the process.
