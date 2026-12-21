"""Black-box checks for the two installed examples. Run from a checkout or extracted ZIP."""

import os
import runpy
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

ROOT = Path(os.environ.get("EXAMPLE_ROOT", "included/improved/skills")).resolve()


class TestBounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        module = runpy.run_path(str(ROOT / "pydantic-partial-updates/examples/bounds.py"))
        cls.bounds = module["Bounds"]
        cls.apply = staticmethod(module["apply_patch"])

    def setUp(self):
        self.payload = {"firstIndex": 3, "lastIndex": 9, "label": "line", "enabled": False}
        self.before = self.bounds.model_validate(self.payload)

    def test_patch_preserves_omissions_and_explicit_defaults(self):
        for delta in ({}, {"firstIndex": 0}, {"enabled": True}, {"label": None}, {"enabled": False, "label": ""}):
            with self.subTest(delta=delta):
                result = self.apply(self.before, delta)
                self.assertEqual(result.model_dump(mode="json", by_alias=True), self.payload | delta)
                self.assertEqual(self.before.model_dump(by_alias=True), self.payload)

    def test_validate_final_state_once(self):
        self.assertEqual(self.apply(self.before, {"firstIndex": 9}).first_index, 9)
        result = self.apply(self.before, {"firstIndex": 10, "lastIndex": 15})
        self.assertEqual((result.first_index, result.last_index), (10, 15))
        for delta in ({"firstIndex": 10}, {"lastIndex": 2}):
            with self.subTest(delta=delta), self.assertRaises(ValidationError):
                self.apply(self.before, delta)
        self.assertEqual(self.before.model_dump(by_alias=True), self.payload)

    def test_patch_rejects_bad_types_and_spelling(self):
        for delta in (
            {"enabled": 1},
            {"lastIndex": "8"},
            {"firstIndex": None},
            {"firstIndex": -1},
            {"first_index": 1},
            {"firstIndex": 1, "first_index": 2},
            {"extra": True},
        ):
            with self.subTest(delta=delta), self.assertRaises(ValidationError):
                self.apply(self.before, delta)

    def test_nullable_is_required_for_complete_state(self):
        with self.assertRaises(ValidationError):
            self.bounds.model_validate({"firstIndex": 0, "lastIndex": 3})
        self.assertIsNone(self.bounds.model_validate({"firstIndex": 0, "lastIndex": 3, "label": None}).label)
        schema = self.bounds.model_json_schema()
        self.assertEqual(set(schema["required"]), {"firstIndex", "lastIndex", "label"})


class TestBooks(unittest.TestCase):
    collection = "/v1/books"
    item = "/v1/books/42"

    @classmethod
    def setUpClass(cls):
        module = runpy.run_path(str(ROOT / "fastapi-router-contracts/examples/books.py"))
        cls.create = staticmethod(module["create_app"])

    def setUp(self):
        self.client = self.enterContext(TestClient(self.create()))
        self.book = {"id": 42, "title": "West", "stars": 4, "note": "draft"}
        response = self.client.post(self.collection, json=self.book)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), self.book)

    def test_readback_and_app_isolation(self):
        self.assertEqual(self.client.get(self.item).json(), self.book)
        with TestClient(self.create()) as other:
            self.assertEqual(other.get(self.item).status_code, 404)
        conflict = self.client.post(self.collection, json=self.book | {"title": "East"})
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(self.client.get(self.item).json(), self.book)

    def test_explicit_resets_and_empty_patch(self):
        expected = self.book.copy()
        for delta in ({"stars": 0}, {}, {"note": None}, {"note": ""}):
            response = self.client.patch(self.item, json=delta)
            self.assertEqual(response.status_code, 200)
            expected.update(delta)
            self.assertEqual(response.json(), expected)
            self.assertEqual(self.client.get(self.item).json(), expected)

    def test_rejected_write_preserves_state(self):
        for delta in (
            {"id": 3},
            {"title": "East"},
            {"stars": -1},
            {"stars": 6},
            {"stars": True},
            {"stars": "2"},
            {"stars": None},
            {"note": 2},
            {"note": None, "stars": 7},
        ):
            with self.subTest(delta=delta):
                self.assertEqual(self.client.patch(self.item, json=delta).status_code, 422)
                self.assertEqual(self.client.get(self.item).json(), self.book)

    def test_missing_and_delete(self):
        self.assertEqual(self.client.patch(self.collection + "/12", json={"stars": 1}).status_code, 404)
        self.assertEqual(self.client.get(self.collection + "/bad").status_code, 422)
        response = self.client.delete(self.item)
        self.assertEqual((response.status_code, response.content), (204, b""))
        self.assertEqual(self.client.get(self.item).status_code, 404)
        self.assertEqual(self.client.delete(self.item).status_code, 404)

    def test_openapi_agrees_with_mounted_routes(self):
        spec = self.client.get("/openapi.json").json()
        self.assertEqual(set(spec["paths"]), {self.collection, self.collection + "/{book_id}"})
        paths = spec["paths"]
        detail = paths[self.collection + "/{book_id}"]
        self.assertEqual(set(detail), {"get", "patch", "delete"})
        self.assertNotIn("content", detail["delete"]["responses"]["204"])
        for operation, status in (
            (paths[self.collection]["post"], "201"),
            (detail["patch"], "200"),
            (detail["get"], "200"),
        ):
            schema = operation["responses"][status]["content"]["application/json"]["schema"]
            fields = spec["components"]["schemas"][schema["$ref"].split("/")[-1]]["properties"]
            self.assertEqual(set(fields), set(self.book))


if __name__ == "__main__":
    unittest.main()
