"""Verify book write formats through the mounted app and its published schema."""

import json
import runpy
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

EXAMPLE = Path.cwd() / "included/improved/skills/fastapi-router-contracts/examples/books.py"
BOOK = {"id": 7, "title": "North", "stars": 3, "note": "draft"}
COLLECTION = "/v1/books"
ITEM = f"{COLLECTION}/7"


class BookMedia(unittest.TestCase):
    def setUp(self):
        self.app = runpy.run_path(str(EXAMPLE))["create_app"]()
        self.client = self.enterContext(TestClient(self.app))

    def test_path_aliases_cannot_select_or_modify_a_book(self):
        for number in (0, 1, -1, 10):
            book = {**BOOK, "id": number}
            self.assertEqual(self.client.post(COLLECTION, json=book).status_code, 201)
            self.assertEqual(self.client.get(f"{COLLECTION}/{number}").json(), book)
        shelf = self.app.state.shelf
        original = {key: value.model_dump() for key, value in shelf.books.items()}
        for alias in ("1_0", "1.0", "01", "-01", "+1", "-0", "%201", "1%20", "1e0"):
            for method in ("GET", "PATCH", "DELETE"):
                with self.subTest(alias=alias, method=method):
                    body = {"stars": 0} if method == "PATCH" else None
                    response = self.client.request(method, f"{COLLECTION}/{alias}", json=body)
                    self.assertEqual(response.status_code, 422)
                    self.assertEqual(
                        response.json()["detail"],
                        [{"loc": ["path", "book_id"], "type": "int_parsing", "msg": "Expected an integer"}],
                    )
                    self.assertEqual({key: value.model_dump() for key, value in shelf.books.items()}, original)

    def test_published_formats_and_error_models(self):
        paths = self.client.get("/openapi.json").json()["paths"]
        for path, method in [(COLLECTION, "post"), (f"{COLLECTION}/{{book_id}}", "patch")]:
            operation = paths[path][method]
            self.assertEqual(set(operation["requestBody"]["content"]), {"application/json"})
            error = operation["responses"]["415"]["content"]["application/json"]["schema"]
            self.assertEqual(error["$ref"], "#/components/schemas/BookError")

    def test_reject_before_decoding_or_writing(self):
        for method, path, payload in [("POST", COLLECTION, BOOK), ("PATCH", ITEM, {"note": None})]:
            if method == "PATCH":
                self.assertEqual(self.client.post(COLLECTION, json=BOOK).status_code, 201)
            for types in [
                (),
                ("text/plain",),
                ("application/merge-patch+json",),
                ("application/json-patch+json",),
                ("application/json", "application/json"),
                ("application/json", "text/plain"),
            ]:
                for body in (json.dumps(payload).encode(), b"{"):
                    with self.subTest(method=method, types=types, body=body):
                        headers = [("Content-Type", value) for value in types]
                        response = self.client.request(method, path, content=body, headers=headers)
                        self.assertEqual(response.status_code, 415)
                        self.assertIsInstance(response.json()["detail"], str)
                        stored = self.client.get(ITEM)
                        if method == "POST":
                            self.assertEqual(stored.status_code, 404)
                        else:
                            self.assertEqual(stored.json(), BOOK)
                            self.assertEqual(self.app.state.shelf.books[7].revision, 1)

    def test_utf8_required_before_create_and_patch(self):
        headers = {"Content-Type": "application/json; charset=utf-8"}
        encodings = ("utf-16", "utf-32", "utf-16-le", "utf-16-be", "utf-32-le", "utf-32-be")
        for index, encoding in enumerate(encodings):
            create_id = index + len(encodings)
            book = BOOK | {"id": index}
            item = f"{COLLECTION}/{index}"
            for method, path, payload in [
                ("POST", COLLECTION, book | {"id": create_id}),
                ("PATCH", item, {"stars": 0}),
            ]:
                with self.subTest(method=method, encoding=encoding):
                    if method == "PATCH":
                        self.assertEqual(self.client.post(COLLECTION, json=book).status_code, 201)
                    body = json.dumps(payload).encode(encoding)
                    response = self.client.request(method, path, content=body, headers=headers)
                    # A marked stream contains invalid UTF-8. Unmarked ASCII text
                    # with interleaved zeros is valid UTF-8 but malformed JSON.
                    expected = 400 if encoding in ("utf-16", "utf-32") else 422
                    self.assertEqual(response.status_code, expected)
                    if method == "POST":
                        self.assertEqual(self.client.get(f"{COLLECTION}/{create_id}").status_code, 404)
                    else:
                        self.assertEqual(self.client.get(item).json(), book)
                        self.assertEqual(self.app.state.shelf.books[index].revision, 1)

    def test_utf8_text_and_optional_signature_survive_the_wire(self):
        headers = {"Content-Type": "application/json"}
        book = BOOK | {"title": "Café 🐋"}
        body = json.dumps(book, ensure_ascii=False).encode("utf-8-sig")
        self.assertEqual(self.client.post(COLLECTION, headers=headers, content=body).status_code, 201)
        patch = '{"note":"北"}'.encode()
        self.assertEqual(self.client.patch(ITEM, headers=headers, content=patch).status_code, 200)
        self.assertEqual(self.client.get(ITEM).json(), book | {"note": "北"})

    def test_parameterized_json_round_trip(self):
        headers = {"Content-Type": "Application/JSON; charset=utf-8"}
        created = self.client.post(COLLECTION, headers=headers, content=json.dumps(BOOK))
        self.assertEqual(created.status_code, 201)
        updated = self.client.patch(ITEM, headers=headers, content=b'{"note":null,"stars":0}')
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(self.client.get(ITEM).json(), BOOK | {"note": None, "stars": 0})

    def test_validation_errors_exclude_submitted_data(self):
        self.assertEqual(self.client.post(COLLECTION, json=BOOK).status_code, 201)
        marker = "unpublished-fixture"
        for method, path, body, location in [
            ("POST", COLLECTION, {"id": 8, "note": marker}, ["body", "title"]),
            ("POST", COLLECTION, {"id": 8, "title": [marker]}, ["body", "title"]),
            ("PATCH", ITEM, {"stars": marker}, ["body", "stars"]),
            ("PATCH", ITEM, {marker: "other"}, ["body"]),
            ("PATCH", ITEM, [marker], ["body"]),
            ("GET", f"{COLLECTION}/{marker}", None, ["path", "book_id"]),
            ("DELETE", f"{COLLECTION}/{marker}", None, ["path", "book_id"]),
        ]:
            with self.subTest(method=method, location=location):
                result = self.client.request(method, path, json=body)
                self.assertEqual(result.status_code, 422)
                self.assertNotIn(marker, result.text)
                errors = result.json()["detail"]
                self.assertEqual(len(errors), 1)
                self.assertEqual(set(errors[0]), {"loc", "type", "msg"})
                self.assertEqual(errors[0]["loc"], location)
                self.assertTrue(errors[0]["msg"])
                self.assertTrue(errors[0]["type"])
                self.assertEqual(self.client.get(COLLECTION + "/8").status_code, 404)
                self.assertEqual(self.client.get(ITEM).json(), BOOK)
                self.assertEqual(self.app.state.shelf.books[7].revision, 1)

    def test_book_errors_stay_local_to_the_router(self):
        @self.app.get("/other/{count}")
        def other(count: int):
            return count

        ordinary = self.client.get("/other/not-an-integer")
        self.assertEqual(ordinary.status_code, 422)
        self.assertEqual(ordinary.json()["detail"][0]["loc"], ["path", "count"])
        paths = self.client.get("/openapi.json").json()["paths"]
        content = paths["/other/{count}"]["get"]["responses"]["422"]["content"]
        self.assertNotEqual(content["application/json"]["schema"]["$ref"], "#/components/schemas/BookValidationError")

    def test_multiple_field_errors_keep_public_locations(self):
        result = self.client.post(COLLECTION, json={"id": True, "stars": 6, "unknown": "draft"})
        self.assertEqual(result.status_code, 422)
        self.assertCountEqual(
            [(err["loc"], err["type"]) for err in result.json()["detail"]],
            [
                (["body", "id"], "int_type"),
                (["body", "title"], "missing"),
                (["body", "stars"], "less_than_equal"),
                (["body"], "extra_forbidden"),
            ],
        )

    def test_validation_schema_matches_malformed_json_response(self):
        spec = self.client.get("/openapi.json").json()
        for path, methods in ((COLLECTION, ["post"]), (COLLECTION + "/{book_id}", ["get", "patch", "delete"])):
            for method in methods:
                content = spec["paths"][path][method]["responses"]["422"]["content"]
                self.assertEqual(
                    content["application/json"]["schema"]["$ref"], "#/components/schemas/BookValidationError"
                )
        models = spec["components"]["schemas"]
        detail = models["BookValidationError"]["properties"]["detail"]
        self.assertEqual(detail["items"]["$ref"], "#/components/schemas/BookFieldError")
        self.assertEqual(set(models["BookFieldError"]["properties"]), {"loc", "type", "msg"})
        result = self.client.post(
            COLLECTION, content=b'{"unpublished-fixture":', headers={"Content-Type": "application/json"}
        )
        self.assertEqual(result.status_code, 422)
        self.assertNotIn("unpublished-fixture", result.text)
        self.assertEqual(result.json()["detail"][0]["type"], "json_invalid")
        self.assertEqual(result.json()["detail"][0]["loc"], ["body"])
