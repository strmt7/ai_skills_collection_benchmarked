# GitHub workflow inventory

Run the inventory from the checkout with the project's Python reporting
dependencies installed.

```sh
python tools/report_workflow_contracts.py > workflow-contracts.json
```

The JSON is keyed by workflow path. Each entry includes a source SHA-256,
trigger filters and schedules, declared permissions, concurrency, and jobs.
Job entries show runners, matrix inputs, dependencies, and output declarations.
Steps preserve their order and include the exact action reference, selected setup
and artifact inputs, and a digest of inline commands. Use job dependencies and
artifact names or patterns to trace handoffs. Reusable calls include their
reference and input names. Matrix values and expressions appear as declared.
Source hashes use the same normalized UTF-8 line endings as the pin auditor.

Run the same command against another checkout with `--root /path/to/checkout`.
Diff the reports to review changes to triggers, inputs, and artifact paths.
Use `--workflow` with an exact repository-relative workflow path when you need
one entry. The command validates the inventory and emits the same JSON schema
with only the selected workflow. An unknown path exits with status 1 and a JSON
diagnostic on standard error.

```sh
python tools/report_workflow_contracts.py --workflow .github/workflows/offline-validation.yml
```

Use the [stable-action audit](../tools/audit_workflow_versions.py) for upstream
release resolution. For run outcomes, effective permissions, required checks, and
workflow enablement, consult GitHub's Actions and rules APIs on the revision
you are qualifying. The [release work order](../data/development_plan.json)
links dated observations of those settings and the release hold.
