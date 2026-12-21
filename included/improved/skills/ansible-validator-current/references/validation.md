# Detect a stale setting

Use a Linux controller with Ansible Core and sh. Run from the skill
directory in a disposable environment. The play uses local files only.

```sh
(
set -eu
work=$(mktemp -d)
work=$(cd "$work" && pwd)
trap 'rm -rf "$work"' EXIT
cp examples/site.yml "$work/"
cd "$work"
printf 'other=keep\nqueue_size=1\n' > queue.conf
ansible-playbook -i localhost, site.yml --list-hosts
ansible-playbook -i localhost, site.yml --check
printf 'other=keep\nqueue_size=1\n' | cmp - queue.conf
ansible-playbook -i localhost, site.yml
printf 'other=keep\nqueue_size=8\n' | cmp - queue.conf
ansible-playbook -i localhost, site.yml
printf 'other=keep\nqueue_size=8\n' | cmp - queue.conf
)
```

Expect one local host. The preview and first application should each
report one change. The repeat should report zero. A pattern matching
only the desired value can append a second key and still converge on
the next run. The byte comparison catches that error.

This exercise assumes at most one existing queue key. For inputs with
duplicates, define a policy first and add an independent check for it.
