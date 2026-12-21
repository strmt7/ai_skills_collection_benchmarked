"""Exercise Azure's synchronous downloader over local synthetic range responses."""

import json
import runpy
import sys
from io import BytesIO

from azure.storage.blob import ContainerClient


def exercise(copy, fixture, payload, mode, size, seekable):
    class Response(fixture["Reply"]):
        def stream_download(self, pipeline, **kwargs):
            return self

        def __iter__(self):
            yield self.data

        def __len__(self):
            return len(self.data)

        def body(self):
            return self.data

    class Transport(fixture["LocalTransport"]):
        def send(self, request, **kwargs):
            if request.method != "GET" or not request.url.endswith("/samples/a/b"):
                raise AssertionError("Unexpected request")
            span = request.headers["x-ms-range"].removeprefix("bytes=")
            start, end = map(int, span.split("-"))
            stop = min(end + 1, len(payload))
            self.calls.append([start, stop])
            data = payload[start:stop]
            reply = Response(
                request,
                206,
                {
                    "content-length": str(len(data)),
                    "content-range": f"bytes {start}-{stop - 1}/{len(payload)}",
                    "x-ms-blob-type": "BlockBlob",
                    "etag": '"v1"',
                },
            )
            reply.data = data
            reply.response = reply
            reply.content_length = len(data)
            return reply

    class Sink(BytesIO):
        def seekable(self):
            return seekable

        def tell(self):
            if not seekable:
                raise AssertionError("Queried the position of a pipe")
            return super().tell()

        def write(self, data):
            if mode == "short":
                return super().write(data[:2])
            if mode == "stalled":
                return 0
            if mode == "interrupted" and self.getvalue():
                raise OSError("interrupted")
            return super().write(data)

    transport = Transport()
    with (
        ContainerClient(
            "https://sample.blob.core.windows.net",
            "samples",
            transport=transport,
            credential=fixture["FixtureIdentity"](),
            retry_total=0,
            max_single_get_size=size,
            max_chunk_get_size=size,
        ) as client,
        Sink() as sink,
    ):
        try:
            result = copy(client, "a/b", sink)
        except OSError:
            result = "error"
        return dict(
            result=result, written=len(sink.getvalue()), exact=sink.getvalue() == payload, ranges=transport.calls
        )


def main():
    copy = runpy.run_path(sys.argv[1])["copy_blob"]
    fixture = runpy.run_path(sys.argv[2])
    payload = b"head\x00tail"
    report = {}
    valid = True
    for target in ("file", "pipe"):
        for mode, size in (("normal", 4), ("short", 16), ("stalled", 16), ("interrupted", 4)):
            row = exercise(copy, fixture, payload, mode, size, target == "file")
            report[f"{target}-{mode}"] = row
            if mode == "normal":
                valid &= row["exact"] and row["result"] == len(payload) and row["ranges"] == [[0, 4], [4, 8], [8, 9]]
            else:
                valid &= row["result"] == "error" and not row["exact"]
    print(json.dumps(report, sort_keys=True))
    return int(not valid)


if __name__ == "__main__":
    raise SystemExit(main())
