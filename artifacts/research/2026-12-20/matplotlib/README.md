# Plot distributions with Matplotlib 3.11

Use `tick_labels` for the category names on a box plot. Set
`orientation="horizontal"` to put the categories on the vertical axis.
Check the medians against your data before sharing the figure. The outlier
in the first group below changes its mean while the median stays at 3.

```python
import matplotlib.pyplot as plt

groups = [[1, 3, 100], [2, 4, 8, 20]]
with plt.rc_context({"axes.facecolor": "#f0f0f0"}):
    fig, ax = plt.subplots(layout="constrained")
    try:
        parts = ax.boxplot(groups, tick_labels=["short", "long"], orientation="horizontal")
        ax.set_xlabel("Duration (minutes)")
        fig.canvas.draw()
        assert [label.get_text() for label in ax.get_yticklabels()] == ["short", "long"]
        assert [line.get_xdata().tolist() for line in parts["medians"]] == [[3, 3], [6, 6]]
        fig.savefig("durations.png", dpi=150)
    finally:
        plt.close(fig)
```

For batch jobs, select the Agg backend before importing pyplot. When saving a
style sheet, put double quotes around colors that start with a hash. For
example, use `axes.facecolor: "#1e1e1e"` in the `.mplstyle` file. Reload the
file with `matplotlib.rc_params_from_file(path, fail_on_error=True,
use_default_template=False)` and compare the parsed values with the settings
you intended. A preview drawn from an in-memory dictionary can look correct
even if the file lost colors.

## Compare groups without SciPy

Save [distributions.py](distributions.py) beside [dark.mplstyle](dark.mplstyle).
Run `python distributions.py` in a scratch directory with NumPy and Matplotlib
installed. It writes `durations.png`. To plot your own measurements, import
`compare` from the script and pass a mapping of group names to finite samples
in the same units. Save and close the returned figure as in the example above.

The two panels share a scale. All groups use the same bin edges, and each
histogram has area one, so you can compare shapes across unequal group sizes.
Use counts instead if group size matters. Pass `fit=True` only when a normal
model makes sense. The dashed curves use the population standard deviation
and stop at the data range or five standard deviations from the mean.
Constant groups have no fitted curve.

Run `python -I -B verify_distributions.py` with the [check](verify_distributions.py)
in the same folder to verify bin masses, fitted densities, style reload,
image output and figure cleanup. This example leaves the bundled scripts intact.

## Which bundled examples work?

We ran the [pinned examples](../../../../included/skills/by-category/science-research-data-analysis/latest-release-community/matplotlib/SKILL.md)
on Windows and Linux with Python 3.14.10, Matplotlib 3.11.2 and NumPy 2.5.5.
The mirror remains unchanged.

| Example | What happened |
| --- | --- |
| Line, scatter, bar, heatmap, contour, violin and 3D | All seven produced nonblank PNGs in both environments. |
| Histogram | The sample fits a normal distribution using SciPy. Adding SciPy 1.18.1 made this example render. |
| Box | The bundled example passed `labels`, which this Matplotlib version rejected. |
| Default combined figure | Without SciPy the histogram stopped execution. With SciPy the box plot stopped it. |
| Saved style presets | Four of five reloaded with all settings intact. The dark preset lost five color settings even though the preview rendered. |

The [replay](probe.py) exercises the ten plot commands and five presets in
temporary directories. It checks image decoding and variation, then separately
checks labels, median positions, the quoted color and cleanup. It does not
grade visual quality or agent performance.

To repeat the study, use a fresh Python 3.14.10 environment with the repository's
development and reporting locks. From the repository root run
`python -I -B artifacts/research/2026-12-20/matplotlib/probe.py`. Compare its JSON
with the `reports` entry in [outcomes.json](outcomes.json). Install the
[hashed SciPy wheel requirement](scipy.txt) into that environment and repeat
for the `scipy` entry. The wheel hashes cover Windows x64 and Linux x86-64.
Expect parser warnings when reloading the unmodified dark preset.
