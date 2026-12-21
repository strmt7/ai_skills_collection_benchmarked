"""Paired format controls for the local books and interval examples."""

import os
import runpy
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import ValidationError

ROOT = Path(os.environ.get("EXAMPLE_ROOT", "included/improved/skills"))
BOOKS = "/v1/books"
ITEM = BOOKS + "/7"
DATA = {"id": 7, "title": "Snow", "stars": 4, "note": "draft"}
BODY = b'{"note":null,"stars":0}'


class PatchFormats(unittest.TestCase):
    def setUp(self):
        make = runpy.run_path(str(ROOT / "fastapi-router-contracts/examples/books.py"))["create_app"]
        self.client = self.enterContext(TestClient(make()))
        self.assertEqual(self.client.post(BOOKS, json=DATA).status_code, 201)

    def test_media_type_precedes_body_validation(self):
        for media in (
            "application/merge-patch+json",
            "application/json-patch+json",
            "text/plain",
            "application/x+json",
            None,
        ):
            for body in (BODY, b"{"):
                with self.subTest(media=media, body=body):
                    self.assertEqual(self.client.patch(ITEM, json={"note": "draft", "stars": 4}).json(), DATA)
                    headers = {"Content-Type": media} if media else {}
                    response = self.client.patch(ITEM, content=body, headers=headers)
                    saved = self.client.get(ITEM)
                    self.assertEqual((response.status_code, saved.json()), (415, DATA))

    def test_conflicting_headers_cannot_select_an_update_format(self):
        types = [("Content-Type", "application/json"), ("Content-Type", "application/merge-patch+json")]
        for headers in (types, types[::-1]):
            with self.subTest(headers=headers):
                self.assertEqual(self.client.patch(ITEM, json={"note": "draft", "stars": 4}).json(), DATA)
                result = self.client.patch(ITEM, content=BODY, headers=headers)
                self.assertEqual((result.status_code, self.client.get(ITEM).json()), (415, DATA))

    def test_explicit_resets_preserve_members(self):
        headers = {"Content-Type": "Application/JSON; charset=utf-8"}
        response = self.client.patch(ITEM, content=BODY, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(ITEM).json(), DATA | {"note": None, "stars": 0})

    def test_bad_json_and_invalid_values(self):
        for body in (b"{", b"null", b"[]", b'{"stars":null}'):
            with self.subTest(body=body):
                response = self.client.patch(ITEM, content=body, headers={"Content-Type": "application/json"})
                self.assertEqual((response.status_code, self.client.get(ITEM).json()), (422, DATA))

    def test_contract(self):
        path = self.client.get("/openapi.json").json()["paths"][BOOKS + "/{book_id}"]
        self.assertEqual(set(path["patch"]["requestBody"]["content"]), {"application/json"})
        self.assertIn("415", path["patch"]["responses"])
        self.assertNotIn("415", path["get"]["responses"])


class ValueSemantics(unittest.TestCase):
    def test_absence_and_null_are_different(self):
        module = runpy.run_path(str(ROOT / "pydantic-partial-updates/examples/bounds.py"))
        before = {"firstIndex": 1, "lastIndex": 3, "label": "x", "enabled": False}
        original = module["Bounds"](**before)
        update = module["apply_patch"]
        for delta in ({}, {"label": None}, {"enabled": True}, {"firstIndex": 0, "lastIndex": 0}):
            changed = update(original, delta)
            self.assertEqual(changed.model_dump(by_alias=True), before | delta)
        for invalid in (None, [], {"label": None, "enabled": None}, {"firstIndex": 4}):
            with self.assertRaises(ValidationError):
                update(original, invalid)
        self.assertEqual(original.model_dump(by_alias=True), before)


if __name__ == "__main__":
    unittest.main()
