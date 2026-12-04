---
name: wiki-llms-index
description: Build a compact llms.txt documentation index or a local llms-full.txt export from existing project guides and wiki pages.
license: MIT
metadata:
  source: microsoft/skills
  source-commit: a2c05249c4a20103dd954ca702467aa328aac031
  revision-status: experimental-unbenchmarked
---

# Build a documentation index

Select the published guides or local wiki pages readers need first. Describe
what each page covers. Add a short summary when it helps readers choose a link.
Reserve `Optional` for pages readers can skip on the first pass.

Use the [manifest example](references/manifest.md) and render a draft.

```sh
python scripts/render_llms_txt.py index.json
```

Place the reviewed index at the documentation root. Resolve local links from
that location. Use a separate manifest when a nested wiki needs different
relative links. Preserve an existing index until the replacement is reviewed.

For an expanded local export, add each page's source file to the manifest and
pass `--full`. Keep the short index as the first entry point.
