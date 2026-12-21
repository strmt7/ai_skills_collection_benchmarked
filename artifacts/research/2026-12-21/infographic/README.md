# Export a single infographic to PNG

Use this [standalone example](export_card.py) for a trusted static HTML card.
Start with [the sample](card.html). Check the units, labels and denominator
before drawing. The sample shows 30 of 40 completed inspections. Its 544-pixel
bar dedicates 408 pixels to completed work and 136 to the remainder.

In an isolated Python environment, run these commands from this directory.
Install Chromium into the environment's own cache by setting
`PLAYWRIGHT_BROWSERS_PATH` to an empty private directory for the session.

```text
python -m pip install playwright==1.66.1 Pillow==13.0.0 greenlet==3.5.6
python -m playwright install chromium --only-shell
python export_card.py card.html inspections.png 640 360
python test_card.py
```

Mark exactly one element with `data-export`. Place it at the top left with no
body margin. Give it the requested pixel dimensions. Use inline styles and
embedded images. Keep scripts, remote assets, CSS image backgrounds and
interactive canvases out of the card. The example uses Chromium offline with
page scripts disabled. Inspect the final image for clipped labels, substitutions
and overlaps. Automated checks cannot assess meaning or every layout defect.

Choose a new PNG name on a filesystem that supports hard links. The exporter
decodes the result, checks dimensions and rejects single-color output before
publishing. If another writer creates that name first, its file stays intact.
The [tests](test_card.py) check the actual bar colors and areas, ten invalid
pages, cleanup and competing outputs.

## Choosing an upstream version

The [locked skill](../../../../docs/research-infographic-export.md) and
[November release](https://github.com/aizzaku/aiz-infographic/releases/tag/v2026.11.10)
have different export contracts. The release exporter produces PNG only.
Use a fresh output directory for each run. Run the release checker before
export, inspect warnings and verify the exact requested canvas and output.
Keep a pristine HTML copy if you need to remove editor dependencies.

Two local [replays](results.json) of the published helpers agreed.

| Input | Checker | Exporter | Consequence |
| --- | --- | --- | --- |
| One 320 × 180 card | Passed | 640 × 360 PNG | Default scale doubles each dimension. |
| Missing image | Failed | Exited zero with warnings | A PNG alone cannot establish completeness. |
| Two matching cards | Passed | Captured the first | Require a unique selector or export separate documents. |
| No matching card after a successful export | Not run | Failed | The previous PNG remained unchanged. |

Injecting twice kept one copy of each block. Stripping the blocks left a
stylesheet link in the document. The test inspected that link as text only.
No injected page was loaded.

To repeat, use `python probe.py <release-directory>` with the
[exact source revision](https://github.com/aizzaku/aiz-infographic/tree/4cb7acb98ae5a8cc1b7445f3c3d070281bb285f7).
The probe checks the five helper and asset digests before running local
synthetic cases. The release exporter briefly serves the synthetic directory
on loopback. The standalone example needs no server. Neither test measures
agent performance or qualifies the full upstream package for redistribution.
