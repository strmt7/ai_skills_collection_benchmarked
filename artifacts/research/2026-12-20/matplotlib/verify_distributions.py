"""Check the example, plotted data, file contents and figure lifetime with Agg."""

import json
import os
import runpy
import tempfile
from contextlib import chdir
from pathlib import Path
from statistics import NormalDist
from unittest.mock import patch

HERE = Path(__file__).resolve().parent


def check():
    import matplotlib as mpl
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.axes import Axes
    from matplotlib.colors import to_hex
    from PIL import Image

    initial = plt.rcParams.copy()
    example = HERE / "distributions.py"
    compare = runpy.run_path(str(example), run_name="__main__")["compare"]
    assert not plt.get_fignums()
    assert all(plt.rcParams[k] == initial[k] for k in initial if k != "backend")
    with Image.open("durations.png") as image:
        rgb = image.convert("RGB")
        assert rgb.getpixel((0, 0)) == (30, 30, 30)
        assert all(lo < hi for lo, hi in rgb.getextrema())
    colors = mpl.rc_params_from_file(HERE / "dark.mplstyle", fail_on_error=True, use_default_template=False)
    for key in ("figure.facecolor", "figure.edgecolor", "axes.facecolor", "legend.facecolor", "savefig.facecolor"):
        assert to_hex(colors[key]) == "#1e1e1e"

    for bad in ({}, {"a": []}, {"a": [np.nan]}, {"a": [np.inf]}, {"a": [[1]]}):
        with np.testing.assert_raises(ValueError):
            compare(bad, "ms")
    groups = {"varying": [1, 3, 5, 7], "fixed": [6, 6], "single": [2]}
    with (
        patch.object(Axes, "hist", side_effect=RuntimeError("draw failed")),
        np.testing.assert_raises_regex(RuntimeError, "draw failed"),
    ):
        compare(groups, "ms")
    assert not plt.get_fignums()
    with plt.rc_context(colors):
        fig = compare(groups, "ms", fit=True)
        try:
            fig.canvas.draw()
            boxes, hist = fig.axes
            assert [t.get_text() for t in boxes.get_yticklabels()] == list(groups)
            assert boxes.get_xlim() == hist.get_xlim() and hist.get_xlabel() == "ms"
            assert len(hist.patches) == 3
            edges = np.histogram_bin_edges([1, 3, 5, 7, 6, 6, 2], bins="sturges")
            for polygon, values in zip(hist.patches, groups.values(), strict=True):
                x, y = polygon.get_xy().T
                widths = np.diff(x)
                np.testing.assert_allclose(np.unique(x), edges)
                area = (widths * y[:-1])[widths > 0]
                np.testing.assert_allclose(area.sum(), 1)
                counts, _ = np.histogram(values, edges)
                np.testing.assert_allclose(area, counts / len(values))
            (curve,) = hist.lines
            assert curve.get_label() == "varying normal fit"
            reference = NormalDist(4, 5**0.5)
            np.testing.assert_allclose(curve.get_ydata(), [reference.pdf(x) for x in curve.get_xdata()], rtol=1e-12)
        finally:
            plt.close(fig)
    fig = compare({"narrow": [1, 2, 3], "remote": [10000]}, "ms", fit=True)
    try:
        (curve,) = fig.axes[1].lines
        np.testing.assert_allclose(max(curve.get_ydata()), NormalDist(2, (2 / 3) ** 0.5).pdf(2), rtol=1e-4)
    finally:
        plt.close(fig)
    assert not plt.get_fignums()
    print(json.dumps({"matplotlib": mpl.__version__, "numpy": np.__version__, "groups": list(groups)}))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Run with assertions enabled")
    with tempfile.TemporaryDirectory() as folder, chdir(folder):
        os.environ.update(MPLBACKEND="Agg", MPLCONFIGDIR=folder, OPENBLAS_NUM_THREADS="1")
        check()
