"""Compare groups in shared units. The caller owns the returned figure."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def compare(groups, unit, *, fit=False):
    """Plot each group separately. Optional curves use population standard deviations."""
    samples = [(label, np.asarray(values, dtype=float)) for label, values in groups.items()]
    if not samples or any(x.ndim != 1 or not x.size or not np.isfinite(x).all() for _, x in samples):
        raise ValueError("Provide at least one group of finite, nonempty, one-dimensional data")

    labels, arrays = zip(*samples, strict=True)
    edges = np.histogram_bin_edges(np.concatenate(arrays), bins="sturges")
    fig, (boxes, hist) = plt.subplots(2, 1, sharex=True, layout="constrained")
    try:
        boxes.boxplot(arrays, orientation="horizontal", tick_labels=labels)
        for label, values in samples:
            _, _, patches = hist.hist(values, bins=edges, density=True, histtype="step", linewidth=2, label=label)
            if fit and (sigma := values.std()) > 0:
                # Sample the peak even when another group's range is much wider.
                mean = values.mean()
                x = np.linspace(max(edges[0], mean - 5 * sigma), min(edges[-1], mean + 5 * sigma), 500)
                z = (x - mean) / sigma
                density = np.exp(-0.5 * z**2) / (sigma * np.sqrt(2 * np.pi))
                hist.plot(x, density, "--", color=patches[0].get_edgecolor(), label=f"{label} normal fit")
        hist.set(xlabel=unit, ylabel="Density")
        hist.legend()
        return fig
    except Exception:
        plt.close(fig)
        raise


if __name__ == "__main__":
    with plt.style.context(Path(__file__).with_name("dark.mplstyle")):
        figure = compare({"Morning": [2, 3, 5, 6, 8], "Evening": [4, 6, 8, 10]}, "Duration (minutes)")
        try:
            figure.savefig("durations.png", dpi=150)
        finally:
            plt.close(figure)
