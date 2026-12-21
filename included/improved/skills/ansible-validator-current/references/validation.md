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

# The final assignment already looks correct.
printf 'queue_size=1\n  queue_size = 8\n' > queue.conf
chmod 0640 queue.conf
cp queue.conf original
for phase in preview apply; do
    set --
    if [ "$phase" = preview ]; then set -- --check; fi
    status=0
    ansible-playbook -i localhost, site.yml "$@" || status=$?
    test "$status" -eq 2
    cmp original queue.conf
    test "$(stat -c %a queue.conf)" = 640
done
)
```

Expect one local host. The preview and first application should each
report one change. The repeat should report zero. A pattern matching
only the desired value can append a second key and still converge on
the next run. The byte comparison catches that error.

Both duplicate runs should fail at the assertion with the message
`Resolve duplicate queue_size assignments before applying this play.`
Check the failure reason as well as the exit status. Two equal assignments
are ambiguous too. A single assignment with spaces or tabs is normalized.
Lines starting with a comment marker are left alone.

Use this exercise with a small, single-writer, UTF-8 file with LF endings,
no sections and one assignment per line. The play reads the file into
memory before editing. For larger files or a different grammar, validate
with the application's own parser and use its supported update mechanism.
