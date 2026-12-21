# Render a typed setting

Use a Linux controller with Ansible Core and sh. From the skill directory,
run the following in a disposable environment. The inventory contains
only the local controller. The example uses no external collections.

```sh
(
set -eu
work=$(mktemp -d)
work=$(cd "$work" && pwd)
trap 'rm -rf "$work"' EXIT
cp examples/site.yml examples/workers.j2 "$work/"
cd "$work"
ansible-playbook -i localhost, site.yml --syntax-check
ansible-playbook -i localhost, site.yml -e '{"workers":4}' --check
test ! -e workers.conf
ansible-playbook -i localhost, site.yml -e '{"workers":4}'
printf 'workers=4\n' | cmp - workers.conf
ansible-playbook -i localhost, site.yml -e '{"workers":4}'
)
```

Expect one change on the preview and first application, then zero.
The example owns the whole file. To test rejection, pass the string
form instead of JSON before leaving the subshell. The assertion should
fail before the template runs. Verify the original bytes again.
The accepted range of 1 through 32 is specific to this exercise.
