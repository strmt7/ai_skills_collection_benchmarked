# Reviewing a workspace guide

Suppose a shared guide tells every contributor to run `npm run test:unit`
at the root. The root package defines only `build`. The client package
defines `test:unit` and `lint`. CI changes to the client directory before
running those scripts. A guide in the client directory also repeats all
the root rules.

## Check the declarations

Use the optional [script checker](../scripts/check_scripts.py) with
Python 3.11 or later. Replace CHECKER with the path to the packaged
script. Run from the workspace root with a trusted regular manifest.

```text
python CHECKER package.json build test:unit
python CHECKER packages/client/package.json test:unit lint
```

The first command reports position 1 declared and position 2 missing.
The second reports both positions declared. Positions start at one after
the manifest path. Names are exact and case-sensitive. The checker reads
one UTF-8 JSON object up to 1 MiB. It neither prints script bodies nor runs
them. It cannot verify the selected package manager, dependencies, command
safety, lifecycle hooks or test results.

| Exit | Meaning |
| --- | --- |
| 0 | All requested names have nonblank string values. |
| 1 | At least one name is missing or has an invalid value. |
| 2 | Check the arguments, manifest format, duplicate keys and size. |

## Check the same requirement across packages

Suppose both `client` and `worker` must run `test:unit`. Confirm the
intended packages against the workspace definition and CI selection.
Then check each explicit manifest, including packages the last run missed.

```text
python CHECKER packages/client/package.json test:unit --also packages/worker/package.json
```

With `--also`, results appear in `manifests` in argument order. If only
the first package declares the script, the result is

```json
{
  "manifests": [
    {"declared": [1], "missing": [], "invalid": []},
    {"declared": [], "missing": [1], "invalid": []}
  ]
}
```

This exits 1. Repeat `--also` for more files. An unreadable or malformed
file gets its own error and sets exit 2. Other results remain available.
The helper checks the files you name. It cannot infer workspace membership.

For [npm run](https://docs.npmjs.com/cli/v12/commands/npm-run/), compare
the actual working directory and workspace flags. With `--if-present`,
an absent script can leave the overall exit at zero. A script that runs
and fails can still fail the command. Verify a result from each required
package. Check [lifecycle scripts](https://docs.npmjs.com/cli/v12/using-npm/scripts/)
when validation depends on a pre- or post-step. With `--ignore-scripts`,
an explicitly requested script can run without those steps.

## Revise only what the evidence supports

Keep the root build instruction in the shared guide. Give the client test
and lint commands a clear working directory. Remove duplicated policy only
after confirming the shared guide still applies when work starts inside
the client. If a client-specific rule conflicts with the shared policy,
surface the conflict instead of silently choosing one.

A possible client instruction follows.

> From `packages/client`, run `npm run test:unit` for component tests and
> `npm run lint` for style checks. Run the full build from the workspace
> root as described in the shared guide.

Before adopting this text, verify the checks really cover those tasks.
If only the manifests and CI definitions were inspected, say so in the
review. A script named `test:unit` could still be a placeholder.
