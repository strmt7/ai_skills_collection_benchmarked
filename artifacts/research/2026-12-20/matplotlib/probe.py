"""Run the pinned Matplotlib mirror with the Agg backend in disposable directories."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = "k-dense-ai-scientific-agent-skills-scientific-skills-matplotlib-skill-md"
MODES = ("line", "scatter", "bar", "histogram", "heatmap", "contour", "box", "violin", "3d", "all")


def source():
    row = json.loads(Path("data/improvement_ledger.json").read_bytes())["skills"][SKILL]
    folder = Path(row["mirrored_path"]).resolve(strict=True)
    records = row["research"]["resources"]
    files = {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in folder.rglob("*")
        if p.is_file()
    }
    if files != {k: v["sha256"] for k, v in records.items()}:
        raise ValueError("Unexpected mirror content")
    return folder, files


def check_image(path):
    from PIL import Image

    with Image.open(path) as image:
        image.load()
        if image.format != "PNG" or min(image.size) < 200 or not any(a < b for a, b in image.getextrema()[:3]):
            raise ValueError("Invalid or blank PNG")


def check_examples(temp):
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib import rc_params_from_file
    from matplotlib.colors import to_hex

    # Unequal sample sizes and a large outlier distinguish medians from means.
    groups = [[1, 3, 100], [2, 4, 8, 20]]
    names = ["short", "long"]
    style = temp / "quoted.mplstyle"
    style.write_text('axes.facecolor: "#1e1e1e"\n', encoding="utf-8")
    params = rc_params_from_file(style, fail_on_error=True, use_default_template=False)
    previous = plt.rcParams["axes.facecolor"]
    with plt.rc_context(params):
        fig, ax = plt.subplots()
        try:
            artists = ax.boxplot(groups, tick_labels=names, orientation="horizontal")
            fig.canvas.draw()
            if [tick.get_text() for tick in ax.get_yticklabels()] != names or to_hex(ax.get_facecolor()) != "#1e1e1e":
                raise ValueError("Category labels or axes color changed")
            for median, expected in zip(artists["medians"], [3, 6], strict=True):
                np.testing.assert_array_equal(median.get_xdata(), [expected, expected])
            fig.savefig(temp / "control.png")
            check_image(temp / "control.png")
        finally:
            plt.close(fig)
    if plt.get_fignums() or plt.rcParams["axes.facecolor"] != previous:
        raise ValueError("Figure or style escaped its scope")
    return {"labels": names, "medians": [3, 6], "axes_facecolor": "#1e1e1e"}


def replay(temp):
    src, files = source()
    import matplotlib as mpl
    import numpy as np

    def run(script, *args):
        return subprocess.run(
            [sys.executable, "-I", "-B", src / "scripts" / script, *args], cwd=temp, capture_output=True, timeout=60
        )

    scipy_version = None
    if importlib.util.find_spec("scipy") is not None:
        import scipy

        scipy_version = scipy.__version__
    plots = {}
    for mode in MODES:
        output = temp / ("plot.png" if mode == "all" else mode + ".png")
        args = [] if mode == "all" else ["--plot-type", mode, "--output", output.name]
        proc = run("plot_template.py", *args)
        if proc.returncode == 0:
            check_image(output)
            plots[mode] = "rendered"
        elif (
            proc.returncode == 1
            and not output.exists()
            and b"ModuleNotFoundError: No module named 'scipy'" in proc.stderr
        ):
            plots[mode] = "missing scipy"
        elif (
            proc.returncode == 1
            and not output.exists()
            and b"Axes.boxplot() got an unexpected keyword argument 'labels'" in proc.stderr
        ):
            plots[mode] = "unsupported labels"
        else:
            raise RuntimeError((mode, proc.returncode, proc.stderr[-500:]))
    tree = ast.parse((src / "scripts/style_configurator.py").read_bytes())
    presets = next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "STYLE_PRESETS"
    )
    styles = {}
    for name, preset in presets.items():
        dest = temp / (name + ".mplstyle")
        proc = run("style_configurator.py", "--preset", name, "--output", dest.name, "--preview")
        proc.check_returncode()
        check_image(temp / (name + "_preview.png"))
        actual = mpl.rc_params_from_file(dest, use_default_template=False)
        expected = mpl.RcParams(preset)
        styles[name] = sorted(
            k for k in set(expected) | set(actual) if k not in actual or k not in expected or actual[k] != expected[k]
        )
    return dict(
        resources=[{"path": name, "sha256": value} for name, value in sorted(files.items())],
        matplotlib=mpl.__version__,
        numpy=np.__version__,
        scipy=scipy_version,
        plots=plots,
        style_mismatches=styles,
        control=check_examples(temp),
    )


def main():
    if not __debug__:
        raise ValueError("Use an unoptimized interpreter")
    with tempfile.TemporaryDirectory() as name:
        temp = Path(name)
        os.environ.update(
            MPLBACKEND="Agg", MPLCONFIGDIR=str(temp / "mpl"), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1"
        )
        print(json.dumps(replay(temp), sort_keys=True))


if __name__ == "__main__":
    main()
