# Verify Next.js cache and analysis behavior

Read `next.config.*`, any wrapper scripts and the installed CLI help. Keep the
lockfile, runtime, application inputs and fixture workload fixed. With native
SWC unavailable on a platform, use the installed Webpack option if supported.
[Bundler and platform support](https://nextjs.org/docs/app/api-reference/turbopack)

| Setting | Default onset | Default output path |
| --- | --- | --- |
| `experimental.turbopackFileSystemCacheForDev` | Next.js 16.1 | `.next/dev/cache/turbopack` |
| `experimental.turbopackFileSystemCacheForBuild` | Next.js 16.3 | `.next/cache/turbopack` |

Next.js 16.0 introduced separate opt-in flags. Project overrides and `distDir`
change the effective behavior. Check the CI restoration step against the build
cache location. In an environment that never restores its cache, the official
build guidance recommends `turbopackFileSystemCacheForBuild: false` to avoid
writing unused artifacts.
[Cache settings and version history](https://nextjs.org/docs/app/api-reference/config/next-config-js/turbopackFileSystemCache)

## Development working files

Next.js 16.5.0 can generate managed content in `AGENTS.md` during `next dev`.
When the project's existing instructions must stay fixed, check the installed
release's options. In 16.5.0, merge `agentRules: false` and
`experimental.agentUpgrade: false` into the existing configuration. The paired
fixture starts verified default generation and exact preservation with both
options disabled.
[Tagged Next.js configuration](https://github.com/vercel/next.js/blob/62f94d4a9a8fc30e79a6295413cfeba462ab75ac/packages/next/src/server/config-shared.ts)

## Build and analyze

Run commands through the package manager already used by the locked project.
For an npm project with Next.js installed, inspect help, build and generate a
bundle analysis snapshot with:

```bash
npm exec --offline -- next build --help
npm exec --offline -- next build
npm exec --offline -- next analyze --help
npm exec --offline -- next analyze --output --snapshot baseline
```

The snapshot and UI files go under `<distDir>/diagnostics/analyze`. Compare
snapshots for the same project and workspace conditions. Choose the supported
Webpack report integration for a project that builds with Webpack.
[Next.js CLI reference](https://nextjs.org/docs/app/api-reference/cli/next)

## Native build evidence

A Linux fixture used Next.js 16.5.0, Node 26.13.1 and React 19.3.1. The implicit
Turbopack build, explicit Turbopack rebuild, explicit cache-disabled build and
Webpack build all emitted the expected page. The default produced 20 Turbopack
cache files. The cache directory was absent with explicit disable and in the
Webpack run. `next analyze --output --snapshot baseline` saved the analysis in
its own output directory. Both isolated development requests returned HTTP 200
and wrote a development cache. Record cold and warm timings separately when
measuring performance.
[Next.js 16.5.0 release](https://github.com/vercel/next.js/releases/tag/v16.5.0)
