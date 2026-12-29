---
name: bash-script-validator-current
description: Validate Bash and shell scripts, investigate CI exit codes and pipeline failures, review quoting and portability, and reproduce defects with ShellCheck and focused runtime tests.
license: Apache-2.0
---

# Validate a shell script

## Choose a procedure

- **Review a supplied snippet** (`review-shell`). Work only from the
  prompt. Trace a success and a failure through each stage, redirection
  and status check. State the assumed interpreter and what needs a run.
- **Inspect the implementation** (`inspect-shell`). Read the caller,
  script and tests. Locate the first point where data or an exit status
  can change unnoticed. Separate observed facts from hypotheses.
- **Write a regression** (`test-shell`). Read the code and existing tests.
  Add an isolated case that checks both the caller's result and the
  state left behind. Do not edit the implementation or claim a pass.
- **Reproduce and verify** (`verify-shell`). Review the code and tests.
  Run authorized isolated checks only. Report the first failing stage
  and the evidence for any recovery. Leave edits to a separate step.

## Establish the contract

Start with the exact caller. A shebang selects the interpreter for direct
execution. An explicit `sh file`, `bash -e file` or sourced file uses the
caller's chosen shell and options. Record the version, working directory,
locale, available utilities, input format and expected statuses. Check the
contract before changing any error handling.

## Start with the smallest reproducible failure

1. Read the script and the files it sources. Identify inputs, writes,
   child processes, cleanup paths and what a caller consumes. Use a
   disposable directory with synthetic data. Replace external operations
   with controlled stand-ins before running an unfamiliar script.
2. Run the target shell's syntax check. For Bash, use `bash -n -- script.sh`.
   Run ShellCheck in the actual dialect and retain the rule IDs. Investigate
   missing sources and dynamic includes separately. Record what the tools
   could inspect. Syntax and lint cannot verify the result of a command.
3. Reproduce the failing invocation. Capture stdout, stderr and exit status
   separately. Compare the output bytes and filesystem effects as well as
   status. Keep traces private because expanded arguments can contain data.
4. After a proposed fix, repeat the failure, the normal case and a
   neighboring boundary under the original caller. State any untested shell
   or platform. Report which check distinguishes the two versions.

## Review the data path

- Pass argument lists with quoted positional parameters or Bash arrays.
  Test a leading dash, whitespace, a glob and a newline as literal data.
  Confirm each utility's option and pattern rules. Shell quoting alone
  does not make a regular expression literal.
- Distinguish an empty result from a failed read. Exercise empty input,
  an unterminated final line and a failure after partial output. If the
  last record matters, verify the reader handles it.
- Identify which pipeline stages must finish. In Bash, capture
  `statuses=("${PIPESTATUS[@]}")` immediately after the pipeline on the
  branch that needs the values. A later command overwrites them.
  A consumer that exits early may prevent upstream validation.
- Inspect the destination even on failure. With `producer | sort > report`,
  the output redirection can destroy a good report before either command
  finishes. Turning on `pipefail` changes the status, with no rollback.
  Try the [published file checks](references/validation.md#check-the-published-file).
- Check command substitutions and functions used in conditions under
  the caller's actual error mode. A declaration can mask a substitution's
  exit status. Split declaration and assignment when the status matters.
  For POSIX shell, redesign Bash-specific checks using the target shell's
  supported constructs.

Try the [compressed record exercise](references/validation.md) to see
why a pipeline's final status can be ambiguous even with `pipefail`.
