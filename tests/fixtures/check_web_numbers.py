"""Check JSON integer interoperability in the isolated web replay environment."""

import json
import runpy
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

SKILLS = Path(__file__).resolve().parents[2] / "included/improved/skills"
LIMIT = 9_007_199_254_740_991


class WebNumbers(unittest.TestCase):
    def test_interval_updates(self):
        api = runpy.run_path(str(SKILLS / "pydantic-partial-updates/examples/bounds.py"))
        bounds = api["Bounds"]
        for schema in (
            api["PATCH"].json_schema(),
            bounds.model_json_schema(),
            bounds.model_json_schema(mode="serialization"),
        ):
            for name in ("firstIndex", "lastIndex"):
                field = schema["properties"][name]
                self.assertEqual((field["minimum"], field["maximum"]), (0, LIMIT))
        original = bounds(firstIndex=0, lastIndex=1, label=None, enabled=False)
        for apply, encode in ((api["apply_patch"], dict), (api["apply_json"], lambda d: json.dumps(d).encode())):
            patch = {"firstIndex": LIMIT, "lastIndex": LIMIT}
            result = apply(original, encode(patch))
            self.assertEqual(bounds.model_validate_json(result.model_dump_json()), result)
            self.assertEqual(result.model_dump(), patch | {"label": None, "enabled": False})
            for invalid in (-1, True, 1.0, LIMIT + 1, LIMIT + 2):
                with self.assertRaises(ValidationError):
                    apply(original, encode({"lastIndex": invalid}))
        with self.assertRaises(ValidationError):
            api["apply_patch"](original, {"lastIndex": 10**5000})
        self.assertEqual(original.model_dump(), {"firstIndex": 0, "lastIndex": 1, "label": None, "enabled": False})

    def test_book_schemas(self):
        app = runpy.run_path(str(SKILLS / "fastapi-router-contracts/examples/books.py"))["create_app"]()
        with TestClient(app) as client:
            schema = client.get("/openapi.json").json()
        models = schema["components"]["schemas"]
        fields = [models[name]["properties"]["id"] for name in ("NewBook", "BookView")]
        for operation in ("get", "patch", "delete"):
            parameters = schema["paths"]["/v1/books/{book_id}"][operation]["parameters"]
            (path,) = [p for p in parameters if p["in"] == "path" and p["name"] == "book_id"]
            fields.append(path["schema"])
        for field in fields:
            self.assertEqual((field["type"], field["minimum"], field["maximum"]), ("integer", -LIMIT, LIMIT))

    def test_book_identity(self):
        app = runpy.run_path(str(SKILLS / "fastapi-router-contracts/examples/books.py"))["create_app"]()
        with TestClient(app) as client:
            for sign in (-1, 1):
                number = sign * LIMIT
                created = client.post("/v1/books", json={"id": number, "title": "North"})
                self.assertEqual(created.status_code, 201)
                wire_id = json.loads(created.content, parse_int=float)["id"]
                self.assertEqual(wire_id, number)
                url = f"/v1/books/{int(wire_id)}"
                self.assertEqual(client.get(url).json(), created.json())
                for outside in (sign * (LIMIT + 1), sign * (LIMIT + 2)):
                    rejected = client.post("/v1/books", json={"id": outside, "title": "South"})
                    self.assertEqual(rejected.status_code, 422)
                    self.assertNotIn(outside, app.state.shelf.books)
                    bad = f"/v1/books/{outside}"
                    self.assertEqual(client.get(bad).status_code, 422)
                    self.assertEqual(client.patch(bad, json={"stars": 2}).status_code, 422)
                    self.assertEqual(client.delete(bad).status_code, 422)
                self.assertEqual(client.get(url).json(), created.json())
