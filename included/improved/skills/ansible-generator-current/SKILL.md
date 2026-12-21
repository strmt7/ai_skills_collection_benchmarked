---
name: ansible-generator-current
description: Write Ansible playbooks, roles, inventories and Jinja templates. Design idempotent tasks, typed variables and handlers with a repeatable convergence check.
license: Apache-2.0
---

# Author an Ansible change

Start with the intended final state on one host. Identify which files or
settings the play owns, which must survive, and what a second run should
report. Check the project's Ansible Core version, collection requirements,
inventory format and existing role boundaries before adding structure.

## Choose the ownership boundary

- For a whole file, render a deterministic template. Omit timestamps and
  sort unordered values. Validate the candidate before replacing the file
  when the target application supplies a validator.
- For one setting in a hand-edited file, match the key in both its old and
  desired forms. Decide how to handle duplicate keys. A last-match edit
  cannot establish uniqueness.
- Use fully qualified modules supported by the target platform. Avoid
  shell commands when a module represents the desired state. If a command
  is necessary, define its failure and change signals independently.

## Wire the smallest complete change

Keep user overrides in role defaults and environment choices in inventory.
Use a role argument specification or assertions to reject invalid inputs
before mutation. Plain extra variables such as `-e workers=4` supply strings.
Pass JSON for integers and booleans. Check the actual type before conversion.

Notify a handler from the task that owns the changed resource. If a later
task needs the new service state immediately, reason through all pending
handlers before flushing them. Do not restart services on every run.

## Demonstrate convergence

Confirm the resolved host list before applying anything. Exercise a
disposable target first. Compare check mode, initial application and
a second application against the actual resource. Introduce drift and
verify repair. Retry with an invalid input and confirm that the previous
result survived. Report unsupported checks and any remaining rollout risk.

The [local template exercise](references/validation.md) needs only Ansible
Core. This maintained adaptation is unbenchmarked for agent effectiveness.
