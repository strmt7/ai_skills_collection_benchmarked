"""Replay local JSON text contracts against source or an extracted library."""

import json
import os
import runpy
from pathlib import Path

from fastapi.testclient import TestClient

root = Path(os.environ.get("EXAMPLE_ROOT", "included/improved/skills"))
books = runpy.run_path(str(root / "fastapi-router-contracts/examples/books.py"))
bounds = runpy.run_path(str(root / "pydantic-partial-updates/examples/bounds.py"))
headers = {"content-type": "application/json"}


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def check():
    app = books["create_app"]()
    interval = bounds["Bounds"](firstIndex=1, lastIndex=4, label="old")
    original = {"id": 1, "title": "Sky", "note": "old", "stars": 2}
    url = "/v1/books/1"
    bad = {
        "high": rb'"a\ud800"',
        "low": rb'"\udfff"',
        "reversed": rb'"\udc00\ud800"',
        "bytes": b'"\xed\xa0\x80"',
        "broken": rb'"\ud800X\udc00"',
    }
    with TestClient(app, raise_server_exceptions=False) as client:
        require(client.post("/v1/books", json=original).status_code == 201, "seed")
        for label, token in bad.items():
            body = b'{"id":2,"title":' + token + b"}"
            created = client.post("/v1/books", content=body, headers=headers)
            require(created.status_code == 400 and 2 not in app.state.shelf.books, ("create", label))
            for part in (b'"note":' + token, token + b":1", b'"note":[{"value":' + token + b"}]"):
                reply = client.patch(url, content=b"{" + part + b"}", headers=headers)
                require(reply.status_code == 400, ("patch", label, reply.status_code))
                require(client.get(url).json() == original and app.state.shelf.books[1].revision == 1, "readback")
            for update, value in (
                ("apply_json", b'{"label":' + token + b"}"),
                ("apply_patch", {"label": json.loads(token)}),
            ):
                try:
                    bounds[update](interval, value)
                except ValueError:
                    require(interval.label == "old", "modified original")
                else:
                    raise AssertionError((update, label))
        valid = [rb'"\ud83d\udc1d"', '"🐝"'.encode(), rb'"\\ud800"', rb'"e\u0301"', rb'"\u0000"']
        for revision, token in enumerate(valid, 2):
            expected = json.loads(token)
            reply = client.patch(url, content=b'{"note":' + token + b"}", headers=headers)
            require(reply.status_code == 200 and reply.json()["note"] == expected, "response")
            require(client.get(url).json()["note"] == expected, "stored")
            require(app.state.shelf.books[1].revision == revision, "write count")
            updated = bounds["apply_json"](interval, b'{"label":' + token + b"}")
            require(json.loads(updated.model_dump_json())["label"] == expected, "model round trip")
        require(client.patch(url, json={"note": ["valid"]}).status_code == 422, "ordinary validation")
    return {"invalid_tokens": len(bad), "valid_tokens": len(valid), "status": "passed"}


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True))
