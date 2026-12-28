---
name: python-config-precedence
description: Resolve Python settings across command-line options, environment variables, INI files and defaults. Preserve false and zero, diagnose invalid overrides and test precedence.
compatibility: Trace settings with access to the caller and its tests. Adding cases requires permission to write tests. Verify startup or reload behavior only with an isolated project runner.
license: AGPL-3.0
metadata:
  source: ZMB-UZH/omero-docker-extended
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
  modified: "2026-12-28"
---

# Resolve configuration once

Start at the public entrypoint. Trace where each setting is read and which
value reaches the caller. Write down the existing precedence and when settings
take effect. Match the application's configuration library and validation
rules. Preserve a documented reload policy when moving reads out of imports.

## Choose the check

- **Trace a setting** (`trace-setting`). Read the entrypoint and a caller
  test. For one option, record each source as absent, supplied or invalid,
  then predict the value at the point of use. Check when defaults enter
  the parser. If an omitted flag produces a concrete default, it can hide
  an environment override before the resolver sees the inputs.
- **Test precedence** (`test-precedence`). When you may add tests, give
  adjacent sources different values. Remove just the winner and expect
  the next source to take over. Repeat with an explicit false or zero.
  Keep configuration files and environment overrides local to the test.
- **Verify a setting** (`verify-setting`). Run the relevant project tests
  with isolated inputs. Compare the observed caller behavior with your
  prediction. An in-process test of the resolver alone cannot establish
  what a new process loaded.

If you can only inspect the code, give the predicted result and identify
the missing observation. Report a newly written case as unrun until it
executes.

## Choose a source before converting

Distinguish a missing key from an empty string, zero and false. Avoid
`value or default` for typed settings and `bool(text)` for strings. Define what
blank input means for each field. Fail on an invalid winning value unless the
contract explicitly allows fallback. Identify the field and source in errors
without echoing raw values. Read each override once. A membership test
followed by indexing can perform two reads of a changing mapping. Use
a unique sentinel for absence. When several fields must change together,
load them from a consistent snapshot supplied by the configuration owner.

For command-line flags, test all three states. An omitted `store_true`
option normally supplies false, which can silently turn off a feature
enabled in the environment. Set the parser default to `None` if that means
absent, or use `argparse.SUPPRESS` when `None` is a valid setting. Apply
application defaults only after resolving each field.

Test syntax errors separately from invalid values. A parser can print an
unexpected argument before validation runs. Try a misspelled option with
a distinctive value and a stray positional argument. Check both output
streams for that value. Keep usage and a help hint for syntax errors, and
name the field and source when a recognized option fails validation.

For INI files, section lookups inherit `DEFAULT` before using a getter's
fallback. Use `read_file` on an explicitly opened required path so missing
files remain visible. Specify the encoding and whether a byte-order mark
is allowed. Test a truncated file as well as a valid file saved by the
target editor. Choose interpolation deliberately. Respect the project's
existing path resolution rules, including the base for relative paths.

## Exercise the boundary

[examples/settings.py](examples/settings.py) is a standalone standard-library
example. Pass arguments and an environment mapping to `parse_settings` in
tests. The example prioritizes command-line options, environment, job
section, INI defaults and application defaults, in that order. A supplied
file must be readable and syntactically valid even when every value is
overridden. It accepts UTF-8 with or without one leading byte-order mark.
Malformed encoding and INI syntax raise `ValueError` without printing the
input line. File access errors propagate. Invalid
values in lower-priority sources are ignored. Blank overrides fail.
Use INI booleans and retry counts from 0 to 10 written with one or two
ASCII digits. Adapt those choices to the application.

| Inputs | Expected in this example |
| --- | --- |
| No file and no overrides | Enabled with two retries |
| File enables work, environment supplies `JOB_ENABLED=false` | Disabled |
| INI default is four retries, section says one, `JOB_RETRIES=0` | Zero retries |
| Empty `JOB_RETRIES` with a valid file | Validation error |
| `JOB_ENABLED=yes` and only `--retries 0` | Enabled with zero retries |
| `JOB_ENABLED=yes` and `--disable` | Disabled |
| Both `--enable` and `--disable` | Argument error |
| Unknown option with an attached value | Usage on stderr, exit 2, value omitted |

From the skill directory, try `python examples/settings.py --disable --retries 0`.
It prints only the two resolved demonstration fields. Add `--config PATH`
to read a file relative to the working directory.

Run the real caller with deliberately conflicting sources. Observe behavior,
including a fresh process if values are captured at startup. Verify that a
failed reload cannot leave a mix of old and new settings.
