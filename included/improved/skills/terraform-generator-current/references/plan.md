# Test a service map locally

Copy the [sample directory](sample/main.tf) into a fresh temporary location.
Use a clean CLI environment with local state. The sample uses only the
built-in `terraform_data` resource. It models settings and creates no
workloads. Run these commands from that copy.

```sh
terraform fmt -check
terraform init -backend=false -input=false
terraform validate
terraform test
terraform plan -input=false -var-file=sample.tfvars.json
```

For OpenTofu, use a separate fresh copy and substitute `tofu` for
`terraform`. Checked with Terraform 1.17.3 and OpenTofu 1.13.12.
The [four tests](sample/settings.tftest.hcl) run only plans. They cover
defaults, explicit values, tag overrides and rejected inputs.

The [example inputs](sample/sample.tfvars.json) should plan three new
resources against empty state. The enabled API keeps zero replicas and
overrides only the tier tag. The disabled batch service keeps its key.
The worker defaults to one replica. An empty service map would remove all
managed instances from an existing state. It is not a pause switch.

## Review a rename

Suppose existing local state contains the key `api`. Renaming only that
key to `renamed` ordinarily plans a delete and a create. If the underlying
service is the same, declare the address change in the module as well.

```hcl
moved {
  from = terraform_data.service["api"]
  to   = terraform_data.service["renamed"]
}
```

For the unchanged settings in this example, expect an address move without
a resource replacement. The output map key changes. Check its consumers
before rollout. A fresh plan against empty state cannot test a migration.
