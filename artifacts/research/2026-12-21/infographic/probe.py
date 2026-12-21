"""Exercise the published infographic helpers on synthetic local files only."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HASHES = {
    "scripts/export.py": "957484d3fc2f5538b02a92602342410a493ce9fa4febc3365ec8d89ebe3dfb75",
    "scripts/check.py": "657ab946df05c8ca1625def9b677bee389118790d3ff787c8d1643b600012252",
    "scripts/inject.py": "71c34cb9c0df6b06d545b9ec769968ce8f8ebc91d3740b8887d543c27f5b3b2b",
    "assets/creator-tools.html": "f636e7732b0a25a0e0f2e358fbfb77cec2c2fb8b3e447623dfc13a3d726e71c6",
    "assets/viewer-features.html": "7fff6fe548cbe33ea86a874cd1e15f620fdd4022db129773e893be78d77f447b",
}
HEAD = '<!doctype html><html><head><link rel="icon" href="data:,"></head><body style="margin:0">'
CARD = (
    '<div class="canvas" style="width:320px;height:180px;background:#124578;color:white;font:18px Arial">42 units</div>'
)


def review(source: Path, work: Path) -> dict:
    """Copy only verified helpers and keep the loopback document root separate."""
    for name, digest in HASHES.items():
        data = (source / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected source for {name}")
        target = work / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(data)
    page = work / "pages" / "sample.html"
    page.parent.mkdir()
    png = page.with_suffix(".png")

    def run(script, *args):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(work / "scripts" / script), str(page), *args],
            cwd=work,
            capture_output=True,
            timeout=60,
            check=False,
        )

    def write(body):
        page.write_text(HEAD + body + "</body></html>", encoding="utf-8")

    write(CARD)
    for args in [(), (), ("--strip",)]:
        if run("inject.py", *args).returncode:
            raise RuntimeError("Injection failed")
        markup = page.read_text(encoding="utf-8")
        for kind in ("creator", "viewer"):
            if markup.count(f"<!-- aiz:{kind} -->") != int(not args):
                raise ValueError("Unexpected injected block count")
    result = {"stylesheet_after_strip": "phosphor-icons" in markup}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            result["chromium"] = browser.version
        finally:
            browser.close()
    for name, body in (
        ("single", CARD),
        ("missing_asset", CARD.replace("42 units", '<img src="absent.png" alt="Unavailable">')),
        ("multiple", CARD + CARD.replace("#124578", "#982100")),
    ):
        write(body)
        png.unlink(missing_ok=True)
        checked = run("check.py", "--json")
        if checked.returncode not in (0, 1):
            raise RuntimeError("Checker did not produce a verdict")
        findings = json.loads(checked.stdout)["findings"]
        exported = run("export.py")
        with Image.open(png) as image:
            image.load()
            if image.format != "PNG":
                raise ValueError("Unexpected image type")
            result[name] = {
                "check": checked.returncode,
                "rules": sorted({row["rule"] for row in findings}),
                "export": exported.returncode,
                "warning": b"WARNING:" in exported.stdout,
                "pixels": list(image.size),
                "first_background": image.convert("RGB").getpixel((500, 300)) == (18, 69, 120),
            }
    previous = png.read_bytes()
    write("<p>No canvas</p>")
    failed = run("export.py")
    result["missing_canvas"] = {
        "exit": failed.returncode,
        "stale_png_remains": png.exists() and png.read_bytes() == previous,
    }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    with tempfile.TemporaryDirectory() as directory:
        observations = review(parser.parse_args().source.resolve(strict=True), Path(directory))
    print(
        json.dumps(
            {
                "packages": {key: version(key) for key in ("playwright", "Pillow", "greenlet")},
                "observations": observations,
            },
            indent=2,
        )
    )
