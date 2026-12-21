# Reproduce a warning and a blocked plan

Copy [main.tf](sample/main.tf) and [example.tfvars.json](sample/example.tfvars.json)
into an empty temporary directory. This fixture uses only variables, a
local value, an output and a check. It requires no providers or backend
credentials. Use a fresh directory per engine.

Run these commands individually from the copy. Substitute `tofu` for
`terraform` to repeat with OpenTofu.

```sh
terraform fmt -check
terraform init -backend=false -input=false
terraform validate -json
terraform plan -input=false -detailed-exitcode -json -var-file=example.tfvars.json -out=review.plan
```

Record the plan command's status immediately. With `-detailed-exitcode`,
0 means no changes, 1 means an error and 2 means changes. Configure the
runner to distinguish these outcomes. A wrapper that treats every nonzero
exit as failure would reject a valid change.

For a successful changed plan, inspect `terraform show -json review.plan`.
Read `planned_values.outputs.remaining.value`. The output alone accounts
for the change here. No resource is being created. Discard the saved
plan before the next case so a failed run cannot leave an older result
looking current.

## Vary one input at a time

Start each row from the original values. Keep capacity at 10 and per-pod
units at 2 unless specified.

| Change | Plan exit | Expected result |
| --- | --- | --- |
| Original three replicas | 2 | Four units remain |
| Zero replicas | 2 | Ten units remain |
| Five replicas | 2 | Zero remain and the reserve check warns |
| Six replicas | 1 | The output precondition blocks the plan |
| Fractional or null replica count | 1 | The whole-number rule rejects the input |
| Zero per-pod units | 1 | The positive reservation rule rejects the input |

The reserve check flags exact saturation. If spare capacity is mandatory,
express that policy as a blocking constraint and test the boundary again.
For example, change only the precondition from `<=` to `<` in a copy.
At five replicas the plan now exits with 1. Both the advisory warning and
the blocking error can occur in the same event stream. Collect every
diagnostic and check the exit code regardless of event order.

Do not promote a warning to a guarantee. A remote deployment can also
involve computed values that this local exercise does not cover.
