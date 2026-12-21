"""Observe JSON decoding and subsequent reads without network or persistence."""

import json
import os
import runpy
from pathlib import Path

from fastapi.testclient import TestClient

root = Path(os.environ.get("EXAMPLE_ROOT", "included/improved/skills"))
books = runpy.run_path(str(root / "fastapi-router-contracts/examples/books.py"))
bounds = runpy.run_path(str(root / "pydantic-partial-updates/examples/bounds.py"))
headers = {"content-type": "application/json"}
payloads = {
    "repeated": b'{"stars":5,"stars":1}',
    "escaped": rb'{"stars":4,"st\u0061rs":0}',
    "identical": b'{"note":null,"note":null}',
    "invalid_first": b'{"note":45,"note":"valid"}',
    "overflow": b'{"stars":1e400}',
    "nan": b'{"stars":NaN}',
    "infinity": b'{"stars":Infinity}',
    "negative_infinity": b'{"stars":-Infinity}',
    "malformed": b'{"stars":',
    "valid": b'{"stars":0,"note":null}',
    "literal": rb'{"note":"stars, \"stars\": NaN"}',
}


def observe():
    data = {"id": 7, "title": "Sky", "stars": 3, "note": "before"}
    result = {}
    with TestClient(books["create_app"](), raise_server_exceptions=False) as client:
        for i, (name, body) in enumerate(payloads.items(), 1):
            book = data | {"id": i}
            url = f"/v1/books/{i}"
            if client.post("/v1/books", json=book).status_code != 201:
                raise RuntimeError("Could not establish baseline")
            response = client.patch(url, headers=headers, content=body)
            got = client.get(url)
            if got.status_code != 200:
                raise RuntimeError("Cannot read stored book")
            result[name] = [response.status_code, got.json() == book]
            if name in ("valid", "literal"):
                expected = book | json.loads(body)
                if got.json() != expected or response.json() != expected:
                    raise AssertionError("A valid value did not survive the round trip")
        create = client.post("/v1/books", headers=headers, content=b'{"id":111,"id":112,"title":"A"}')
        result["create"] = [
            create.status_code,
            all(client.get(f"/v1/books/{key}").status_code == 404 for key in (111, 112)),
        ]
        schema = client.get("/openapi.json").json()["paths"]
        result["documented"] = all(
            "400" in schema[path][op]["responses"]
            for path, op in [("/v1/books", "post"), ("/v1/books/{book_id}", "patch")]
        )
    interval = bounds["Bounds"](firstIndex=2, lastIndex=8, label="valid")

    def decoded(current, raw):
        return bounds["apply_patch"](current, json.loads(raw))

    update = bounds.get("apply_json", decoded)
    try:
        changed = update(interval, rb'{"firstIndex":100,"first\u0049ndex":1}')
    except ValueError:
        result["interval"] = "rejected"
    else:
        result["interval"] = changed.first_index
    if interval.first_index != 2:
        raise AssertionError("Original model was modified")
    if update(interval, b'{"firstIndex":0,"enabled":false}').model_dump(by_alias=True) != {
        "firstIndex": 0,
        "lastIndex": 8,
        "enabled": False,
        "label": "valid",
    }:
        raise AssertionError("Reset or omission was lost")
    return result


if __name__ == "__main__":
    import sys

    observed = observe()
    if sys.argv[1:] != ["--observe"]:
        expected = {key: [400, True] for key in payloads}
        expected.update(
            create=[400, True],
            valid=[200, False],
            literal=[200, False],
            malformed=[422, True],
            interval="rejected",
            documented=True,
        )
        if observed != expected:
            raise AssertionError(observed)
    print(json.dumps(observed, sort_keys=True))
