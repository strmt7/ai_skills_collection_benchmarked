---
name: ansible-validator-current
description: Validate Ansible playbooks, roles and inventory. Diagnose check mode surprises, repeated changes, skipped hosts and configuration drift with repeat runs.
license: Apache-2.0
---

# Review an Ansible change

Identify the claim first. A valid YAML document can target the wrong group.
A successful play can skip every relevant task. A zero change count can
hide a command that writes on every invocation.

## Establish scope

Record the controller version, collection versions, playbook, inventory
source, host limit, tags and overrides. Inspect the project's configuration
and plugins before running commands. Use the same options for the preview
and the actual test. Keep full inventory variables and private diffs out
of shared reports.

1. Parse the intended inventory and compare the selected hosts with an
   independently known set. Reject unexpected hosts and empty selection.
2. Run syntax checks and the project's linters. Verify that role dependencies
   resolve. For dynamic includes, exercise each relevant branch with the
   corresponding variables. Static task lists may omit runtime choices.
3. Check privilege, delegation and execution location. A local action can
   run once per remote host. Check shared destinations for competing writes.

## Compare predictions with effects

Run check mode in an authorized disposable environment. Identify skipped
modules, missing registered values and tasks that force execution even in
check mode. Confirm that the preview left the resource unchanged.

Apply the same inputs twice. Compare file content, permissions and any
required service state after each run. Investigate unexpected changes,
ignored failures and unexplained skips. Inspect change reporting and handler
notifications together. Suppressing a change can prevent a required reload.

Introduce a known deviation. Verify that the play repairs it and preserves
unrelated state. For line edits, try an existing wrong value as well as a
missing key. Test conflicting assignments with the intended value last.
A zero change count can leave an earlier value active for a first-match
reader. Follow the consuming program's rules for whitespace, comments and
sections. If duplicates are ambiguous, reject them before any write and
verify that both preview and apply preserve the original bytes and mode.

Report the first divergence, evidence, minimal correction and retest result.
Keep syntax, convergence and rollout evidence separate. The [local drift
exercise](references/validation.md) demonstrates one file contract.
This maintained adaptation is unbenchmarked for agent effectiveness.
