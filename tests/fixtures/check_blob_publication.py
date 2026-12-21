"""Verify publication on a real filesystem with local Azure SDK range responses."""

import hashlib
import runpy
import tempfile
import unittest
from functools import partial
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = Path.cwd() / "included/improved/skills/azure-blob-download/examples"
RESEARCH = ROOT / "artifacts/research/2026-12-18"
verified_destination = runpy.run_path(str(EXAMPLES / "publish.py"))["verified_destination"]
copy_blob = runpy.run_path(str(EXAMPLES / "download.py"))["copy_blob"]
exercise = runpy.run_path(str(RESEARCH / "blob-completion/check_download.py"))["exercise"]
fixture = runpy.run_path(str(RESEARCH / "storage-contracts/check_storage.py"))


class Publication(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.target = Path(directory.name) / "report.bin"
        self.target.write_bytes(b"old")
        self.addCleanup(self.check_directory)

    def check_directory(self):
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])

    def transfer(self, payload, expected):
        def publish(client, name, unused_sink):
            with verified_destination(self.target, expected_sha256=hashlib.sha256(expected).hexdigest()) as stream:
                count = copy_blob(client, name, stream)
                self.assertEqual(self.target.read_bytes(), b"old")
                return count

        return exercise(publish, fixture, payload, "normal", 4, True)["result"]

    def test_multiple_ranges(self):
        payload = b"head\x00tail"
        self.assertEqual(self.transfer(payload, payload), len(payload))
        self.assertEqual(self.target.read_bytes(), payload)

    def test_existing_bytes_or_nonzero_position_rejected_before_fetch(self):
        client = Mock()
        for data, position in ((b"old contents", 0), (b"old contents", 2), (b"", 3)):
            with self.subTest(position=position), BytesIO(data) as output:
                output.seek(position)
                with self.assertRaises(OSError):
                    copy_blob(client, "a/b", output)
                self.assertEqual(output.getvalue(), data)
                self.assertEqual(output.tell(), position)
        client.download_blob.assert_not_called()

    def test_invalid_etag_rejected_before_fetch(self):
        client = Mock()
        for tag in ("", " ", "*", " * ", '"v1","v2"'):
            with self.subTest(tag=tag), BytesIO() as output, self.assertRaises(ValueError):
                copy_blob(client, "a/b", output, etag=tag)
        client.download_blob.assert_not_called()

    def test_etag_on_every_range(self):
        headers = []

        def record(request):
            headers.append(request.http_request.headers.get("If-Match"))

        def transfer(client, name, sink):
            download = partial(client.download_blob, raw_request_hook=record)
            with patch.object(client, "download_blob", download):
                return copy_blob(client, name, sink, etag='"v1"')

        for seekable in (True, False):
            headers.clear()
            result = exercise(transfer, fixture, b"head\x00tail", "normal", 4, seekable)
            self.assertTrue(result["exact"])
            self.assertEqual(result["result"], 9)
            self.assertEqual(headers, ['"v1"'] * 3)

    def test_interrupted_readinto_on_an_empty_destination(self):
        client = Mock()
        client.download_blob.return_value.readinto.side_effect = InterruptedError("transfer")
        with (
            self.assertRaisesRegex(InterruptedError, "transfer"),
            verified_destination(self.target, expected_sha256=hashlib.sha256(b"").hexdigest()) as stream,
        ):
            copy_blob(client, "a/b", stream)
        self.assertEqual(self.target.read_bytes(), b"old")

    def test_changed_version(self):
        self.assertEqual(self.transfer(b"head\x00tail", b"head\x00fail"), "error")
        self.assertEqual(self.target.read_bytes(), b"old")

    def test_interrupted(self):
        digest = hashlib.sha256(b"part").hexdigest()
        with self.assertRaises(InterruptedError), verified_destination(self.target, expected_sha256=digest) as stream:
            stream.write(b"part")
            raise InterruptedError
        self.assertEqual(self.target.read_bytes(), b"old")

    def test_replace_failure(self):
        with patch.object(Path, "replace", side_effect=PermissionError) as replace:
            self.assertEqual(self.transfer(b"data", b"data"), "error")
            replace.assert_called_once_with(self.target)
        self.assertEqual(self.target.read_bytes(), b"old")

    def test_new_empty_file(self):
        self.target.unlink()
        with verified_destination(self.target, expected_sha256=hashlib.sha256(b"").hexdigest().upper()):
            self.assertFalse(self.target.exists())
        self.assertEqual(self.target.read_bytes(), b"")

    def test_bad_digest(self):
        with self.assertRaises(ValueError), verified_destination(self.target, expected_sha256="g" * 64):
            self.fail("Invalid digest allowed a download")
        self.assertEqual(self.target.read_bytes(), b"old")
