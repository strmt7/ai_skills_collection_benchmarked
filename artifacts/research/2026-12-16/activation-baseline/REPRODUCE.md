# Verify comparable activation requests

A pair can agree internally while both requests use different tools or
instructions from the original baseline. The Windows checker now requires
every disabled request to match the verified startup request. It checks
the entire user prompt before excluding that content from this comparison.
The enabled request must match the disabled one plus the exact wrapper.
It preserves the original message envelope and all normalized settings.

Run `python -m pytest -n 0 -q tests/test_package_activation.py` from the
checkout. The matched-change tests add a tool after startup or alter both
requests of the second pair. They cover a changed instruction, an extra
developer message and an unexpected field in the user message. The earlier
implementation accepted all four changes. The revised one rejects them.

Follow the [Windows controller guide](../../../../docs/native-benchmark-controller.md#check-the-baseline-for-unrelated-skills)
to qualify a disposable anonymous client. With that checkout and context,
run `python -I -B probe.py REPO QUALIFICATION` from this folder. The probe
uses the checkout's existing Python test environment and RPC controls. It
creates disposable fixtures and never sends a model prompt. Keep the
native qualification directory outside tracked files.

The [pinned discovery option](https://github.com/openai/codex/blob/50c90d2e9294930c2a5ee77eb106498f1e2a096e/codex-rs/features/src/lib.rs#L376-L377)
is conditional. On this Windows worker, both settings discovered 35 outside
user skills, 38 entries with the three fixtures and 35 after removal.
[Disabling the entries by name](https://learn.chatgpt.com/docs/config-file/config-reference)
left 38 entries listed and none enabled. The setting does not establish
an empty baseline. Use a separate clean worker before any signed-in trial.

Run the full package checks from the same guide, with no name filter, for
both archived packages. Compare the client's SHA-256, qualification and
package hashes in `controls.json`. Each direct run requires 76 sessions and
each library run requires four. Check wrapper hashes against the extracted
entrypoints. The two checkers used the same original packages and exporter.
Keep the [unexplained earlier failure](../../2026-12-15/windows-profile-screen/)
in view. Repeated passes cannot identify its cause. No model was scored.
