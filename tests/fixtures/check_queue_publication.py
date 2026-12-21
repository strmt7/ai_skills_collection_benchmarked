"""Verify Queue Storage acknowledgement order and Event Grid identity at the HTTP boundary."""

import json
import runpy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime
from functools import partial
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from azure.core.credentials import AccessToken
from azure.core.exceptions import HttpResponseError
from azure.storage.queue import QueueClient, QueueMessage
from requests import Response, Session

SKILLS = Path.cwd() / "included/improved/skills"
stock = runpy.run_path(str(SKILLS / "azure-queue-processing/examples/restock.py"))
publisher = runpy.run_path(str(SKILLS / "azure-eventgrid-python/examples/publish.py"))
process_received = runpy.run_path(str(SKILLS / "azure-queue-processing/examples/process.py"))["process_received"]


class OfflineCredential:
    def get_token(self, *args, **kwargs):
        return AccessToken("offline", 0)


class QueuePublication(unittest.TestCase):
    def setUp(self):
        self.calls: list[str] = []
        self.events: list[dict] = []
        self.topic: str | None = None
        self.reject = False
        self.message_id = "message-1"
        self.before_delete = lambda: None
        self.delivery = 0
        self.enterContext(patch.object(Session, "send", self.respond))
        self.queue = self.enterContext(
            QueueClient("https://queue.invalid", "orders", credential=OfflineCredential(), retry_total=0)
        )

    def respond(self, request, **kwargs):
        uri = urlsplit(request.url)
        self.calls.append(request.method)
        response = Response()
        response.request = request
        response.url = request.url
        body = b""
        if uri.hostname == "event.invalid":
            self.assertEqual(request.method, "POST")
            self.assertEqual(uri.path, "/topics/orders:publish" if self.topic else "/api/events")
            (event,) = json.loads(request.body)
            self.events.append(event)
            response.status_code = 400 if self.reject else 200
            body = b"{}"
        else:
            self.assertEqual(uri.hostname, "queue.invalid")
            self.assertTrue(uri.path.endswith(f"/messages/{self.message_id}"))
            params = parse_qs(uri.query)
            response.status_code = 204
            if request.method == "PUT":
                self.assertEqual(params["popreceipt"], [f"received-{self.delivery}"])
                response.headers["x-ms-popreceipt"] = f"renewed-{self.delivery}"
                response.headers["x-ms-time-next-visible"] = "Tue, 01 Jan 2030 00:01:00 GMT"
            else:
                self.assertEqual(request.method, "DELETE")
                self.assertEqual(params["popreceipt"], [f"renewed-{self.delivery}"])
                self.before_delete()
                if self.delivery == 1:
                    response.status_code = 400
                    response.headers["Content-Type"] = "application/xml"
                    response.headers["x-ms-error-code"] = "PopReceiptMismatch"
                    body = b"<Error><Code>PopReceiptMismatch</Code><Message>Stale receipt</Message></Error>"
        response.raw = BytesIO(body)
        response._content = body
        return response

    def publish(self, message):
        item = json.loads(message.content)
        record = publisher["Record"]("/orders", item["id"], "OrderPlaced", datetime.fromisoformat(item["at"]), item)
        endpoint = "https://event.invalid" if self.topic else "https://event.invalid/api/events"
        publisher["publish_batch"](endpoint, OfflineCredential(), [record], namespace_topic=self.topic)

    def deliver(self):
        self.delivery += 1
        message = QueueMessage(
            content=json.dumps({"id": "order-17", "at": "2026-01-03T19:00:00+02:00", "item": "茶"}),
            id="message-1",
            pop_receipt=f"received-{self.delivery}",
        )
        process_received(self.queue, message, self.publish, visibility_seconds=60)

    def check_redelivery(self):
        with self.assertRaises(HttpResponseError):
            self.deliver()
        self.assertEqual(self.calls, ["PUT", "POST", "DELETE"])
        self.deliver()
        self.assertEqual(self.calls, ["PUT", "POST", "DELETE"] * 2)
        first, second = self.events
        self.assertEqual(first, second)
        self.assertEqual((first["source"], first["id"], first["data"]["item"]), ("/orders", "order-17", "茶"))

    def test_namespace_redelivery(self):
        self.topic = "orders"
        self.check_redelivery()

    def test_custom_topic_redelivery(self):
        self.check_redelivery()

    def test_failed_publication_does_not_delete(self):
        self.reject = True
        with self.assertRaises(HttpResponseError):
            self.deliver()
        self.assertEqual(self.calls, ["PUT", "POST"])

    def prepare_stock(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.database = Path(directory) / "inventory #1.db"
        with closing(sqlite3.connect(self.database)) as db, db:
            db.executescript(stock["SCHEMA"])
            db.execute("INSERT INTO stock VALUES ('tea', 4)")

    def snapshot(self):
        with closing(sqlite3.connect(self.database)) as db:
            return db.execute("SELECT * FROM stock ORDER BY sku").fetchall(), db.execute(
                "SELECT * FROM restocks ORDER BY operation"
            ).fetchall()

    def restock(self, payload, message_id="message-1"):
        self.message_id = message_id
        self.delivery += 1
        message = QueueMessage(content=payload, id=message_id, pop_receipt=f"received-{self.delivery}")
        process_received(self.queue, message, partial(stock["commit_restock"], self.database), visibility_seconds=60)

    def test_restock_survives_failed_delete_and_replay(self):
        self.prepare_stock()
        expected = ([("tea", 7)], [("order-1", "tea", 3)])
        self.before_delete = lambda: self.assertEqual(self.snapshot(), expected)
        with self.assertRaises(HttpResponseError):
            self.restock('{"operation":"order-1","sku":"tea","quantity":3}')
        self.assertEqual(self.snapshot(), expected)
        self.restock('{"quantity":3,"sku":"tea","operation":"order-1"}', message_id="message-2")
        self.assertEqual(self.snapshot(), expected)
        self.assertEqual(self.calls, ["PUT", "DELETE"] * 2)
        for sku, quantity in (("tea", 4), ("coffee", 3)):
            with self.assertRaisesRegex(ValueError, "reused"):
                self.restock(json.dumps(dict(operation="order-1", sku=sku, quantity=quantity)))
            self.assertEqual(self.snapshot(), expected)
        self.assertEqual(self.calls[-2:], ["PUT", "PUT"])

    def test_restock_rolls_back_marker_before_retry(self):
        self.prepare_stock()
        payload = '{"operation":"order-2","sku":"rice","quantity":2}'
        with self.assertRaisesRegex(ValueError, "Unknown SKU"):
            self.restock(payload)
        self.assertEqual(self.snapshot(), ([("tea", 4)], []))
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO stock VALUES ('rice', 6)")
        self.restock(payload)
        self.assertEqual(self.snapshot(), ([("rice", 8), ("tea", 4)], [("order-2", "rice", 2)]))
        self.assertEqual(self.calls, ["PUT", "PUT", "DELETE"])

    def test_distinct_operations_with_equal_quantities_both_count(self):
        self.prepare_stock()
        for key in ("first", "second"):
            payload = json.dumps(dict(operation=key, sku="tea", quantity=2))
            if key == "first":
                with self.assertRaises(HttpResponseError):
                    self.restock(payload)
            else:
                self.restock(payload, message_id="message-2")
        self.assertEqual(self.snapshot(), ([("tea", 8)], [("first", "tea", 2), ("second", "tea", 2)]))
        self.assertEqual(self.calls, ["PUT", "DELETE"] * 2)

    def test_invalid_restock_never_deletes_or_changes_stock(self):
        self.prepare_stock()
        for payload in [
            "{}",
            "[]",
            '{"operation":" ","sku":"tea","quantity":1}',
            r'{"operation":"a","sku":"tea","quantity":1,"quanti\u0074y":2}',
            '{"operation":"a","sku":"tea","quantity":true}',
            '{"operation":"a","sku":"tea","quantity":1.0}',
            '{"operation":"a","sku":"tea","quantity":0}',
            '{"operation":"a","sku":"tea","quantity":9223372036854775808}',
        ]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.restock(payload)
        with self.assertRaises(sqlite3.IntegrityError):
            self.restock('{"operation":"a","sku":"tea","quantity":9223372036854775807}')
        self.assertEqual(self.snapshot(), ([("tea", 4)], []))
        self.assertEqual(self.calls, ["PUT"] * 9)

    def test_require_whole_seconds_before_renewal(self):
        message = QueueMessage(content="work", id="message-1", pop_receipt="received-0")
        for value in (True, False, 0, -1, 0.5, 1.7):
            with self.subTest(value=value), self.assertRaises(ValueError):
                process_received(self.queue, message, self.publish, visibility_seconds=value)
        self.assertEqual(self.calls, [])
