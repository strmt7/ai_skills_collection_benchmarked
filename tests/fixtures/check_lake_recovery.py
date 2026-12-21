"""Reconcile ambiguous Data Lake flushes through the SDK with local responses."""

import hashlib
import runpy
import unittest
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from azure.core.credentials import AccessToken
from azure.core.exceptions import HttpResponseError
from azure.core.pipeline.transport import HttpResponse, HttpTransport
from azure.core.utils import CaseInsensitiveDict
from azure.storage.filedatalake import DataLakeFileClient

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "included/improved/skills/azure-datalake-append/examples"
append = runpy.run_path(str(EXAMPLES / "append.py"))["append_chunks"]
verify = runpy.run_path(str(EXAMPLES / "verify_tail.py"))["verify_tail"]
PREFIX = b"start"
PAYLOAD = "é".encode() + b"\0abcdef"
EXPECTED = hashlib.sha256(PAYLOAD).hexdigest()


class Reply(HttpResponse):
    def __init__(self, request, status, headers):
        super().__init__(request, None)
        self.status_code = status
        self.headers = CaseInsensitiveDict(headers)
        self.data = b""

    def read(self):
        return self.data

    def body(self):
        return self.data


class RangeResponse(Reply):
    def __init__(self, request, data, start):
        body = data[start : start + 4]
        super().__init__(
            request,
            206,
            {
                "content-length": str(len(body)),
                "content-range": f"bytes {start}-{start + len(body) - 1}/{len(data)}",
                "x-ms-blob-type": "BlockBlob",
                "etag": '"committed"',
            },
        )
        self.content_length = len(body)
        self.data = body
        self.response = self

    def stream_download(self, pipeline, **kwargs):
        return self

    def __iter__(self):
        yield self.data

    def __len__(self):
        return len(self.data)


class Storage(HttpTransport):
    def __init__(self, outcome):
        self.calls = []
        self.outcome = outcome
        self.committed = PREFIX
        self.pending = b""

    def open(self):
        pass

    def close(self):
        pass

    def __exit__(self, *args):
        self.close()

    def send(self, request, **kwargs):
        if request.headers.get("x-ms-lease-id") != "held":
            raise AssertionError("Missing lease")
        if request.method == "HEAD":
            self.calls.append("size")
            return Reply(request, 200, {"content-length": str(len(self.committed)), "etag": '"committed"'})
        if request.method == "GET":
            if request.headers.get("If-Match") != '"committed"':
                raise AssertionError("Missing read condition")
            span = request.headers["x-ms-range"]
            self.calls.append(span)
            if self.outcome == "lost" and span == "bytes=9-12":
                return Reply(request, 412, {"x-ms-error-code": "ConditionNotMet"})
            return RangeResponse(request, self.committed, int(span.split("=")[1].split("-")[0]))
        query = parse_qs(urlsplit(request.url).query)
        action = query["action"][0]
        self.calls.append(action)
        if request.method != "PATCH" or int(query["position"][0]) != len(self.committed) + len(self.pending):
            raise AssertionError("Unexpected write or offset")
        if action == "append":
            self.pending += request.body
            return Reply(request, 202, {})
        if action != "flush":
            raise AssertionError("Unexpected action")
        if self.outcome != "staged":
            self.committed += self.pending
            self.pending = b""
        if self.outcome == "different":
            self.committed = self.committed[:-1] + b"!"
        raise TimeoutError("Lost flush response")


class Recovery(unittest.TestCase):
    def reconcile(self, outcome):
        store = Storage(outcome)
        with DataLakeFileClient(
            "https://sample.dfs.core.windows.net",
            "samples",
            "log.txt",
            credential=Mock(get_token=Mock(return_value=AccessToken("fixture", 4102444800)), spec=["get_token"]),
            transport=store,
            retry_total=0,
            max_single_get_size=4,
            max_chunk_get_size=4,
        ) as file:
            with self.assertRaisesRegex(TimeoutError, "Lost flush"):
                append(file, 5, [PAYLOAD[:2], PAYLOAD[2:]], lease="held")
            self.assertEqual(
                store.committed + store.pending, PREFIX + (PAYLOAD if outcome != "different" else PAYLOAD[:-1] + b"!")
            )
            reads = [] if outcome == "staged" else ["bytes=5-8", "bytes=9-12"]
            if outcome in {"committed", "different"}:
                reads.append("bytes=13-13")
            try:
                return verify(file, 5, 14, expected_sha256=EXPECTED.upper(), lease="held")
            finally:
                self.assertEqual(store.calls, ["size", "append", "append", "flush", "size", *reads])

    def test_committed(self):
        self.assertEqual(self.reconcile("committed"), 14)

    def test_staged_only(self):
        with self.assertRaisesRegex(OSError, "length"):
            self.reconcile("staged")

    def test_same_size_wrong_tail(self):
        with self.assertRaisesRegex(OSError, "tail differs"):
            self.reconcile("different")

    def test_changed_during_read(self):
        with self.assertRaises(HttpResponseError) as failure:
            self.reconcile("lost")
        self.assertEqual(failure.exception.status_code, 412)

    def test_checkpoint_validation_before_io(self):
        file = Mock()
        for start, end, digest, lease in (
            (True, 14, EXPECTED, None),
            (5, 14.0, EXPECTED, None),
            (-1, 14, EXPECTED, None),
            (5, 5, EXPECTED, None),
            (5, 4, EXPECTED, None),
            (5, 14, "x" * 64, None),
            (5, 14, EXPECTED, " "),
        ):
            with self.assertRaises(ValueError):
                verify(file, start, end, expected_sha256=digest, lease=lease)
        self.assertEqual(file.mock_calls, [])

    def test_missing_version(self):
        file = Mock()
        properties = file.get_file_properties.return_value
        properties.size = 14
        for version in (None, " ", "*"):
            properties.etag = version
            with self.assertRaisesRegex(OSError, "ETag"):
                verify(file, 5, 14, expected_sha256=EXPECTED)
        file.download_file.assert_not_called()

    def test_short_read_even_with_matching_digest(self):
        file = Mock()
        file.get_file_properties.return_value = Mock(size=15, etag='"v1"')
        file.download_file.return_value.chunks.return_value = iter([PAYLOAD])
        with self.assertRaisesRegex(OSError, "tail differs"):
            verify(file, 5, 15, expected_sha256=EXPECTED)
