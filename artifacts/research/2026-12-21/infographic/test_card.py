"""Exercise real Chromium output, failure cleanup and publication races."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import export_card
from PIL import Image


class TestCard(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        self.source = self.folder / "input.html"
        self.sample = Path(__file__).with_name("card.html").read_text(encoding="utf-8")
        self.target = self.folder / "card.png"

    def run_export(self, html):
        self.source.write_text(html, encoding="utf-8")
        export_card.export(self.source, self.target, 640, 360)

    def test_bar_and_cleanup(self):
        self.run_export(self.sample)
        with Image.open(self.target) as png:
            self.assertEqual(png.size, (640, 360))
            self.assertEqual(png.format, "PNG")
            colors = png.convert("RGB").getcolors(640 * 360)
            counts = {rgb: n for n, rgb in colors}
            self.assertEqual(counts[(93, 232, 189)], 408 * 24)
            self.assertEqual(counts[(72, 100, 118)], 136 * 24)
        self.assertEqual(set(self.folder.iterdir()), {self.source, self.target})

    def test_bad_pages_never_publish(self):
        for reason, change in (
            ("exactly one", self.sample.replace("data-export", "")),
            ("exactly one", self.sample.replace("</main>", "</main><div data-export></div>")),
            ("decoded", self.sample.replace("</main>", '<img src="absent.png"></main>')),
            ("static HTML", self.sample.replace("</main>", '<script>document.write("42")</script></main>')),
            ("viewport", self.sample.replace("640px", "639px")),
            ("viewport", self.sample.replace("</main>", '<div style="height:500px"></div></main>')),
            ("background assets", self.sample.replace("#103449", "url(https://example.invalid/missing.png)")),
            ("background assets", self.sample.replace("#103449", "url(missing.png)")),
            ("background assets", self.sample.replace("#103449", "url(data:image/png;base64,abc)")),
            ("single-color", '<body style="margin:0"><div data-export style="height:360px"></div>'),
        ):
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(ValueError, reason):
                    self.run_export(change)
                self.assertEqual(set(self.folder.iterdir()), {self.source})

    def test_existing_and_concurrent_outputs_survive(self):
        def concurrent_writer(*args):
            self.target.write_bytes(b"other writer")
            return b"candidate"

        with patch.object(export_card, "render", side_effect=concurrent_writer) as render:
            for _ in range(2):
                with self.assertRaises(FileExistsError):
                    self.run_export(self.sample)
                self.assertEqual(self.target.read_bytes(), b"other writer")
            self.assertEqual(render.call_count, 1)
        self.assertEqual(set(self.folder.iterdir()), {self.source, self.target})


if __name__ == "__main__":
    unittest.main()
