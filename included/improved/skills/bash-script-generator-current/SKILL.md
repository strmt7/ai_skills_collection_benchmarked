---
name: bash-script-generator-current
description: Write or repair a Bash script or command-line utility, including option parsing, text processing, pipelines, file handling, cleanup and reliable exit statuses. Use when the deliverable runs under Bash.
license: Apache-2.0
---

# Generate a Bash script

Identify the caller and target interpreter first. Check how the repository
invokes the script, which Bash version and external tools are available,
and what the caller considers success. If the caller requires POSIX sh,
use that dialect and its own checks. Running Bash syntax through sh can
fail even with a Bash shebang.

## Define the observable contract

- Specify arguments, stdin, accepted filenames, data format and size.
  Distinguish an empty result from a failed read. Reserve stdout for the
  promised result and send diagnostics to stderr.
- Identify files the script may create or replace. Preserve existing
  targets unless replacement is intended. For generated output, write to
  a private temporary file in the destination directory, validate it and
  publish only after success. Check permissions and replacement semantics.
- Reuse the project's option conventions. Reject extra arguments and
  missing option values. Honor `--` when parsing options. Quote expansions
  and keep argument boundaries with arrays and `"$@"`. Avoid constructing
  shell code from input. For arbitrary filenames use NUL-delimited records
  with compatible producers and consumers.

## Handle failures where they occur

Check critical operations explicitly. Bash can disable the effect of
`set -e` inside functions called as conditions. Declare locals separately
from command substitutions so a declaration cannot hide a failed command.
Capture `$?` immediately in the failure branch, before logging or cleanup.
A negated command has already inverted the status.

Use `pipefail` when a failed producer invalidates the result. Account for
consumers that intentionally stop early. If individual statuses matter,
copy `PIPESTATUS` before running another command. With background jobs,
retain each PID, collect each status with `wait` and clean up only jobs
started by this invocation. Install cleanup once, preserve the original
failure and test interruption. Keep cleanup safe on partial initialization.

## Prove the result

Run syntax checks and ShellCheck for the target dialect, then execute
representative cases in a disposable directory. Check output bytes, stderr,
exit status and filesystem effects. Include empty input, an option-like
filename, an unavailable dependency and a forced failure after partial
output. Confirm reruns do not duplicate or damage data. Report which
interpreters and commands were tested and any unverified assumptions.

See [a literal line counter](references/exit-status.md) for a runnable
example that separates a valid zero count from a failed search.
