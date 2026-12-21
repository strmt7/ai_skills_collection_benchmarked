"""Render one static, self-contained HTML card to a new PNG file."""

import argparse
import io
import os
import tempfile
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright


def render(html: str, width: int, height: int) -> bytes:
    """Capture a single marked element at the specified pixel size without running page scripts."""
    if not (1 <= width <= 8192 and 1 <= height <= 8192 and width * height <= 16_000_000):
        raise ValueError("Provide positive dimensions up to 8192 per side and 16 megapixels")
    failures = []
    with sync_playwright() as engine:
        browser = engine.chromium.launch()
        try:
            page = browser.new_page(
                viewport={"width": width, "height": height},
                device_scale_factor=1,
                java_script_enabled=False,
                offline=True,
                reduced_motion="reduce",
            )
            page.set_default_timeout(10000)
            page.on("requestfailed", lambda _: failures.append("resource"))
            page.on("pageerror", lambda _: failures.append("page"))
            page.route("**/*", lambda route: route.abort())
            page.set_content(html, wait_until="load")
            if page.locator("script, iframe, canvas, object, embed, meta[http-equiv]").count():
                raise ValueError("Provide static HTML without scripts, embedded documents or canvas")
            card = page.locator("[data-export]")
            if card.count() != 1:
                raise ValueError("Mark exactly one element with data-export")
            ready = card.evaluate("""async el => {
                await document.fonts.ready;
                const images = [...document.images];
                for (const img of images) img.loading = 'eager';
                try { await Promise.all(images.map(img => img.decode())); }
                catch { return 'image'; }
                for (const node of document.querySelectorAll('*')) {
                    for (const pseudo of [null, '::before', '::after']) {
                        const style = getComputedStyle(node, pseudo);
                        if (style.backgroundImage.includes('url(') || style.backgroundImage.includes('image-set('))
                            return 'background';
                    }
                }
                const box = el.getBoundingClientRect();
                return [box.x, box.y, box.width, box.height, el.scrollWidth <= el.clientWidth,
                        el.scrollHeight <= el.clientHeight, [...document.fonts].every(f => f.status !== 'error')];
            }""")
            if ready == "image":
                raise ValueError("An image could not be decoded")
            if ready == "background":
                raise ValueError("Use inline images instead of CSS background assets")
            if ready != [0, 0, width, height, True, True, True]:
                raise ValueError("Card must fill the requested viewport without overflow or failed fonts")
            data = page.screenshot(animations="disabled", type="png")
            if failures:
                raise ValueError("Page or asset failed during rendering")
        finally:
            browser.close()
    with Image.open(io.BytesIO(data)) as image:
        image.load()
        if image.format != "PNG" or image.size != (width, height) or image.getcolors(1) is not None:
            raise ValueError("Unexpected or single-color PNG")
    return data


def export(source: Path, destination: Path, width: int, height: int) -> None:
    """Publish a complete file without replacing an earlier result or a concurrent writer."""
    if destination.suffix.lower() != ".png":
        raise ValueError("Choose a PNG destination")
    if destination.exists():
        raise FileExistsError("Choose a new destination")
    data = render(source.read_text(encoding="utf-8"), width, height)
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        candidate = Path(scratch) / "card.png"
        candidate.write_bytes(data)
        os.link(candidate, destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("width", type=int)
    parser.add_argument("height", type=int)
    args = parser.parse_args()
    export(args.source, args.destination, args.width, args.height)
