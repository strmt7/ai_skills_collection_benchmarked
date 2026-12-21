# Check a skill before packaging it

Check the parsed values in `SKILL.md` before updating the recorded hashes.
The [Agent Skills specification](https://agentskills.io/specification)
requires a description of 1–1,024 characters. When present, compatibility
must be 1–500 characters. A name must match the directory. Metadata is a
string-to-string mapping. The optional experimental `allowed-tools` field
uses a space-separated string.

The collection rejects blank values for the required text and for a supplied
compatibility field. Remove an unused compatibility field. Count the parsed
characters, including quoted padding. For maintained skills the manifest
updater and exporter now use the same checks. A failed refresh leaves the
manifest unchanged.

## Research scope

This completes the source research in the [original review](../../../../docs/research-skill-creator.md).
All 18 reviewed resources still match the pinned catalog digests.
Comparing the [locked package](https://github.com/anthropics/skills/tree/2c7ec5e78b8e5d43ea02e90bb8826f6b9f147b0c/skills/skill-creator)
with the [December upstream snapshot](https://github.com/anthropics/skills/tree/c82f95bc9d46711013adb11f692bcd915f559ce0/skills/skill-creator)
found identical paths, modes and 17 identical files. Only the copyright
line in the license appendix changed. We preserved the original mirror.
The earlier review remains the record of its own snapshot.

The skill is relevant when designing instructions, activation boundaries
and comparisons. Creating a single project deliverable does not by itself
require a reusable skill. Use the maintained workflow for development.
The upstream comparison depends on its own client, and a valid package
does not establish that the agent selected the skill or completed a task.

## Repeat the controls

Run `python -m pytest -n 0 -q tests/test_improved_skills.py -k agree_on_maintained_metadata`.
The tests update a disposable package, run the real manifest refresh and
call the exporter with the same bytes. They exercise Unicode boundaries,
missing types, invalid fields, names, tool lists and preservation of the
manifest after failure.

For the comparison in `comparison.json`, create a temporary folder named
`sample` for each case. Use a YAML header with name `sample`, description
`Summarize short project notes.` and a short Markdown body. Change only the
fields listed in each case. Compare the locked `scripts/quick_validate.py`
exit status against the maintained frontmatter check. The original validator
accepted six invalid cases. The new check gave the expected result in all
14. These controls cover authoring and delivery only. The revision,
media workflows, archive behavior and model comparison remain separate.
