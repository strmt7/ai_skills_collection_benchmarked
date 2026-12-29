# Publish a complete report

[The Bash example](../scripts/publish-records.sh) reads a regular gzip
file, sorts distinct lines by byte value and replaces a private report.
It accepts empty input compressed as a valid gzip stream. GNU sort adds
a newline to an unterminated final record.

Use Linux, Bash, GNU gzip and GNU coreutils with `mv --no-copy`. Work in
a new private directory with one writer. Point `script` at the installed
example. The output must be a separate regular file or a new path.

```bash
printf 'pear\napple\npear\n' | gzip -c > fruit.gz
bash "$script" fruit.gz report
cat report
```

Expect `apple` then `pear`, one per line. Repeat with a damaged archive.
The command should fail and leave the old report intact.

## Where publication happens

1. Create a private staging file alongside the destination. Never redirect
   the pipeline into the live report. Sorting can also need scratch space.
2. Wait for decompression and sorting. A bad gzip checksum can surface
   after every line has arrived. If either stage fails, discard the output.
3. Rename the finished file to the exact destination. `-T` prevents moving
   it inside a directory. `--no-copy` forbids a fallback copy. Require
   a filesystem that supports atomic replacement.

The replacement has its own file identity and private permissions. It
does not preserve existing ownership, permissions or hard links. Check
those requirements before adopting this pattern. Interrupted callers
may need to inspect the destination to learn whether the rename committed.
A forced kill can leave staging files behind. Concurrent writers, hostile
directories and durability after power loss require separate designs.
