# Read the matched outcome chart

Download `joint-outcomes.svg` from the matched development report. Each row
shows an observed combination across the three conditions. The bar counts
repetitions with that combination. A single task may contribute several
repetitions. Unscored attempts remain visible.

The lower table gives each task equal weight. Read the first row to find the
share of repetitions where a condition passed and both others failed. The
second row shows the opposite outcome. A range includes possible completions
of missing outcomes. Long fractions round outward for display. The SVG
description keeps exact values and describes every observed combination,
following the [W3C guidance on complex images](https://www.w3.org/WAI/tutorials/images/complex/).

Reproduce the example from the checkout with the following command.

```text
python tools/render_multi_task_chart.py --plan benchmarks/agent-effectiveness/development/multi-task-historical-example.json --view joint --output joint-outcomes.svg
```

Append `--check` to verify the existing chart. Keep all three conditions
in their original roles. To compare a single pair, select the paired view
and specify a baseline instead.

The historical example covers one development task repeated three times.
All three conditions passed each time. This does not establish a performance
advantage or contribute a new trial to the planned study.
