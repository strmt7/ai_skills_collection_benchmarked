"""Replay Azure Files XML listings locally, including an empty middle page."""

import json
import runpy
import sys
from urllib.parse import parse_qs, unquote, urlsplit

from azure.storage.fileshare import ShareDirectoryClient

SNAPSHOT = "2026-01-01T00:00:00.0000000Z"
FILE = '<File><Name Encoded="true">a%2520b.txt</Name><Properties><Content-Length>5</Content-Length></Properties></File>'
CHILD = '<Directory><Name Encoded="true">dir%20A</Name><Properties/></Directory>'
PAGES = {
    ("root", ""): (CHILD + FILE, "more"),
    ("root", "more"): ("", "end"),
    ("root", "end"): ("<File><Name>tail</Name><Properties><Content-Length>0</Content-Length></Properties></File>", ""),
    ("root/dir A", ""): (FILE, ""),
}


def exercise(scope, fixture, case):
    requests = []
    names = []

    class Response(fixture["Reply"]):
        def body(self):
            return self.xml

    class Transport(fixture["LocalTransport"]):
        def send(self, request, **kwargs):
            url = urlsplit(request.url)
            query = parse_qs(url.query)
            if request.method != "GET" or query.get("sharesnapshot") != [SNAPSHOT]:
                raise AssertionError("Unexpected method or snapshot")
            path = unquote(url.path).removeprefix("/samples/")
            marker = query.get("marker", [""])[0]
            if case != "direct" and not marker and query.get("maxresults") != ["256"]:
                raise AssertionError("Unexpected page budget")
            key = (path, marker)
            if key in requests:
                raise AssertionError("Repeated page")
            requests.append(key)
            if case == "late" and marker == "end":
                raise OSError("listing interrupted")
            if case == "child-error" and path != "root":
                raise OSError("child unavailable")
            entries, token = PAGES[key]
            if case == "deep" and path != "root":
                entries = CHILD
            if case == "empty":
                entries, token = "", ""
            reply = Response(request, 200, {"content-type": "application/xml"})
            reply.content_type = "application/xml"
            reply.xml = (
                '<EnumerationResults ServiceEndpoint="https://sample.file.core.windows.net/" ShareName="samples" '
                f'DirectoryPath="{path}"><Prefix/><Marker>{marker}</Marker><MaxResults>3</MaxResults>'
                f"<Entries>{entries}</Entries><NextMarker>{token}</NextMarker></EnumerationResults>"
            ).encode()
            return reply

    with ShareDirectoryClient(
        "https://sample.file.core.windows.net",
        "samples",
        "root",
        snapshot=SNAPSHOT,
        credential=fixture["FixtureIdentity"](),
        token_intent="backup",
        transport=Transport(),
        retry_total=0,
    ) as client:
        status = "complete"
        try:
            if case == "direct":
                names.extend(scope["file_names"](client))
            else:
                depth = {"invalid": -1, "limit": 0}.get(case, 1)
                paths = scope["walk_files"](client, max_depth=depth)
                if case == "early":
                    names.append(next(paths))
                    paths.close()
                    status = "stopped"
                else:
                    names.extend(paths)
        except (ValueError, OSError, OverflowError) as error:
            status = type(error).__name__
    return dict(status=status, names=names, pages=len(requests))


def main():
    scope = runpy.run_path(sys.argv[1])
    fixture = runpy.run_path(sys.argv[2])
    if "walk_files" not in scope:
        print(json.dumps({"direct": exercise(scope, fixture, "direct"), "nested": "unavailable"}))
        return 1
    leaf = "a%20b.txt"
    nested = "dir A/" + leaf
    expected = {
        "direct": ("complete", [leaf, "tail"], 3),
        "nested": ("complete", [nested, leaf, "tail"], 4),
        "child-error": ("OSError", [], 2),
        "deep": ("OverflowError", [], 2),
        "empty": ("complete", [], 1),
        "invalid": ("ValueError", [], 0),
        "limit": ("OverflowError", [], 1),
        "late": ("OSError", [nested, leaf], 4),
        "early": ("stopped", [nested], 2),
    }
    observed = {case: exercise(scope, fixture, case) for case in expected}
    print(json.dumps(observed, sort_keys=True))
    return int(
        any(
            observed[k] != dict(status=status, names=names, pages=pages)
            for k, (status, names, pages) in expected.items()
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
