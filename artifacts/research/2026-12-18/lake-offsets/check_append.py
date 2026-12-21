"""Check Data Lake request ordering and lease propagation with local responses."""

import json
import runpy
import sys
from urllib.parse import parse_qs, urlsplit

from azure.core.exceptions import HttpResponseError


def exercise(append, fixture, case):
    events = []
    bodies = iter(["é".encode(), bytes(1)])
    lease = "local-control"
    options = {} if case in ("boolean", "fraction", "negative", "external") else {"lease": lease}
    if case == "blank":
        options["lease"] = " "
    start = {"boolean": True, "fraction": 1.5, "negative": -1, "stale": 2}.get(case, 5)

    class Transport(fixture["LocalTransport"]):
        def send(self, request, **kwargs):
            if request.headers.get("x-ms-lease-id") != options.get("lease"):
                raise AssertionError("Unexpected lease binding")
            query = parse_qs(urlsplit(request.url).query)
            if request.method == "HEAD":
                events.append("size")
                return fixture["Reply"](
                    request, 200, {"content-length": "5", "etag": '"v1"', "x-ms-blob-type": "BlockBlob"}
                )
            if request.method != "PATCH":
                raise AssertionError("Unexpected method")
            action = query["action"][0]
            position = query["position"][0]
            events.append(action + "@" + position)
            if action == "append" and request.body != next(bodies):
                raise AssertionError("Unexpected append payload")
            if (case == "lost" and action == "append") or (case == "lost-flush" and action == "flush"):
                return fixture["Reply"](request, 412, {"x-ms-error-code": "LeaseIdMismatchWithLeaseOperation"})
            if case == "timeout" and action == "flush":
                raise TimeoutError("unknown result")
            return fixture["Reply"](request, 202 if action == "append" else 200, {})

    def chunks():
        events.append("consume")
        yield b""
        if case != "empty":
            yield "é".encode()
            yield b"\0"

    with fixture["DataLakeFileClient"](
        "https://sample.dfs.core.windows.net",
        "samples",
        "log.txt",
        credential=fixture["FixtureIdentity"](),
        transport=Transport(),
        retry_total=0,
    ) as client:
        try:
            result = append(client, start, chunks(), **options)
        except (ValueError, TypeError, TimeoutError, HttpResponseError) as error:
            result = type(error).__name__
    return [events, result]


def main():
    append = runpy.run_path(sys.argv[1])["append_chunks"]
    fixture = runpy.run_path(sys.argv[2])
    writes = ["consume", "append@5", "append@7", "flush@8"]
    cases = {
        "boolean": [[], "TypeError"],
        "fraction": [[], "TypeError"],
        "negative": [[], "ValueError"],
        "blank": [[], "ValueError"],
        "stale": [["size"], "ValueError"],
        "lost": [["size", "consume", "append@5"], "HttpResponseError"],
        "timeout": [["size", *writes], "TimeoutError"],
        "lost-flush": [["size", *writes], "HttpResponseError"],
        "empty": [["size", "consume"], 5],
        "external": [writes, 8],
        "leased": [["size", *writes], 8],
    }
    observed = {case: exercise(append, fixture, case) for case in cases}
    print(json.dumps(observed, sort_keys=True))
    return int(observed != cases)


if __name__ == "__main__":
    raise SystemExit(main())
