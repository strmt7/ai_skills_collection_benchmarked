# Toolchain maintenance

## Checking Python dependencies

Use a fresh virtual environment with the Python version in the
[pip-audit workflow](../.github/workflows/pip-audit.yml). From the repository root, run

```sh
python -m pip install --require-hashes -r requirements-lock.txt
python tools/audit_dependency_locks.py
```

The audit checks every exact package version in `requirements*-lock.txt` and
`toolchains/*/requirements*.txt`, including pins for other Python versions
and operating systems. It reports the advisory, available fixes and each
affected lockfile. Use `--json` for automation. A finding, incomplete result
or tool failure returns a nonzero exit code.

## Updating a lock

Regenerate the affected lock in its target environment. Preserve the Python
version markers in the shared report lock. For validation and reports,
check that the resolver reproduces the selected versions and hashes.

```sh
python tools/verify_dependency_lock.py --json
python tools/verify_dependency_lock.py --lock requirements-reports-lock.txt --extra reports --json
python -m pip install --dry-run --ignore-installed --require-hashes -r requirements-lock.txt -r requirements-reports-lock.txt -r requirements-coverage-lock.txt
```

For a provider, verify its source manifest, derived installation lock and
native consumer separately. Repeat the audit after each update. When there
is no compatible fixed release, keep the advisory visible and the check
failing. Historical reports describe only the revisions they tested.

## GitHub Actions

GitHub Actions use full commit pins, resolved from all published stable release
pages by [the release auditor](../tools/audit_workflow_versions.py).
Verify each updated action in the affected workflows on the exact commit.
For provider setup and qualification, see the [tool guide](agent-tools.md).
