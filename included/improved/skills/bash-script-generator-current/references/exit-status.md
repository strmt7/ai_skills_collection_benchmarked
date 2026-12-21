# Count lines without masking a failed search

The [example script](../scripts/count-lines.sh) accepts a nonempty
single-line literal and a regular text file. Run it with Bash and a
compatible grep from the installed skill directory. It counts matching
lines, including a final line without a newline. Multiple occurrences
on one line count once. Binary input is outside this example's contract.

Run the following in a disposable copy with no existing sample file.

```bash
printf '%s\n' 'INFO ready' 'ERROR retry' 'ERROR retry' > './-sample log'
bash scripts/count-lines.sh ERROR '-sample log'
bash scripts/count-lines.sh 'not found' '-sample log'
```

The first command that runs the counter prints `2`. The second prints
`0`. Both exit successfully. Try a missing file next and check that the
script exits with status 2 and no count on stdout.

## Why the boundaries matter

Passing a filename as an argument can turn a leading dash into an option.
Opening the file separately also keeps a shell redirection error out of
grep's no-match branch. The pattern follows `-e` so it may start with a
dash. Fixed-string mode treats punctuation literally.

For grep, status 1 means no match and a higher status means failure.
The script buffers just the count, discards partial output on failure and
returns the failing status. A blanket success fallback would turn a read
error into an apparently valid report. When adapting this pattern to another
program, check that program's exit contract first.
