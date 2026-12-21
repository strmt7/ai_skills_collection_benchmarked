# Command parser compatibility

On Windows with CPython 3.14.10, each row in `comparison.json` records
`--help` and `--unknown-cli-contract-option`, in order. Each observation
contains the exit code and SHA-256 of raw stdout and stderr. Both versions
produced identical observations in separate processes with the same script
basename, UTF-8 mode, NO_COLOR=1 and COLUMNS=80. The prior candidate and
the reviewed file hashes are recorded in `review.json`.

Run `python -m pytest tests/test_tools_cli_contract.py -k "public_command_interface or every_tool_prints_help"`
to check fresh parser construction, call signatures and help on the current
checkout. These checks do not qualify operational runs or measure agent gains.
