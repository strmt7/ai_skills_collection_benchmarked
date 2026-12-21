"""Compare live HTTP outcomes with the same app's served OpenAPI response contracts."""

import json
import runpy
import sys
from pathlib import Path

from fastapi.testclient import TestClient


def check(example: Path) -> list[str]:
    app = runpy.run_path(str(example))["create_app"]()
    collection = "/v1/books"
    item = collection + "/7"
    book = {"id": 7, "title": "North", "stars": 3, "note": None}
    observed = []

    with TestClient(app) as client:
        schema = client.get("/openapi.json").json()

        def request(method, url, code, **kwargs):
            result = client.request(method, url, **kwargs)
            label = f"{method} {url} {code}"
            path = collection if url == collection else collection + "/{book_id}"
            responses = schema["paths"][path][method.lower()]["responses"]
            if result.status_code != code or str(code) not in responses:
                raise AssertionError(f"{label}: returned {result.status_code}, documented {list(responses)}")
            declared = responses[str(code)]
            observed.append(label)
            if code == 204:
                if result.content or "content" in declared:
                    raise AssertionError(f"{label}: unexpected body")
                return None
            if result.headers["content-type"].split(";")[0] != "application/json":
                raise AssertionError(f"{label}: response media type")
            ref = declared["content"]["application/json"]["schema"]["$ref"]
            if not ref.startswith("#/components/schemas/"):
                raise AssertionError(f"{label}: expected a local schema")
            model = schema["components"]["schemas"][ref.split("/")[-1]]
            data = result.json()
            if code == 422:
                if not data["detail"] or model["properties"]["detail"]["type"] != "array":
                    raise AssertionError(f"{label}: field error response")
            elif code >= 400:
                if (
                    model["required"] != ["detail"]
                    or set(model["properties"]) != {"detail"}
                    or model["properties"]["detail"]["type"] != "string"
                    or set(data) != {"detail"}
                    or not isinstance(data["detail"], str)
                    or not data["detail"]
                ):
                    raise AssertionError(f"{label}: application error response")
            elif data != book or set(model["properties"]) != set(book):
                raise AssertionError(f"{label}: unexpected book representation")
            return data

        duplicate = {"content": b'{"stars":1,"stars":2}', "headers": {"content-type": "application/json"}}
        request("POST", collection, 400, **duplicate)
        request("POST", collection, 422, json={})
        request("POST", collection, 201, json=book)
        request("POST", collection, 409, json={**book, "title": "duplicate"})
        request("GET", item, 200)
        request("PATCH", item, 400, **duplicate)
        request("PATCH", item, 415, content=b'{"stars":1}', headers={"content-type": "application/merge-patch+json"})
        request("PATCH", item, 422, json={"stars": -1})
        request("GET", item, 200)
        book["stars"] = 0
        request("PATCH", item, 200, json={"stars": 0})
        request("GET", item, 200)
        request("DELETE", item, 204)
        request("GET", item, 404)
        request("PATCH", item, 404, json={"stars": 1})
        request("DELETE", item, 404)
        for method in ("GET", "DELETE"):
            request(method, collection + "/invalid", 422)

    return observed


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
