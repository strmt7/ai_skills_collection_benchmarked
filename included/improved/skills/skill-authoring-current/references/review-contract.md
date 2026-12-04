# Review text outputs offline

Save the input as a UTF-8 JSON array with exactly `id`, `prompt` and
`output_text` string fields per record. Include one to 100 runs in a file up to
2 MiB. IDs must be unique, nonblank and at most 128 characters. Each field can
contain up to 65,536 characters. Empty output text is valid. Use unique JSON keys.

From the directory containing the skill's `SKILL.md`, run the bundled helper
with Python 3.11 or newer. Use explicit input and output paths if the files
live outside that directory.

```sh
python scripts/build_skill_review.py --input runs.json --output review.html
python scripts/build_skill_review.py --input runs.json --output review.html --check
```

The first command creates a new standalone HTML file and refuses overwrites.
The second prints a JSON freshness result and exits `0` for a match or `1` for
missing or different HTML. Freshness checks leave the page untouched.

Open the HTML in a browser. The page displays text as data and uses only its
bundled script and style. It runs offline without a server or external service.
Select `acceptable` or `needs_change` for each run. Export saves `feedback.json`
with the run IDs, verdicts, feedback and review status. A verdict remains
pending until selected. The export becomes `complete` once every run has an
explicit verdict.

Chromium controls cover text display, quoted IDs, multiline feedback and both
partial and completed exports. Use independent scoring for correctness and
retain usage and timing evidence with the experiment.
