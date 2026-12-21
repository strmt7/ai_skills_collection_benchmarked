"""Verify Queue Storage acknowledgement order and Event Grid identity at the HTTP boundary."""

import json
import runpy
import unittest
from datetime import datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from azure.core.credentials import AccessToken
from azure.core.exceptions import HttpResponseError
from azure.storage.queue import QueueClient, QueueMessage
from requests import Response, Session

SKILLS = Path(__file__).resolve().parents[2] / "included/improved/skills"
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
            self.assertTrue(uri.path.endswith("/messages/message-1"))
            params = parse_qs(uri.query)
            response.status_code = 204
            if request.method == "PUT":
                self.assertEqual(params["popreceipt"], [f"received-{self.delivery}"])
                response.headers["x-ms-popreceipt"] = f"renewed-{self.delivery}"
                response.headers["x-ms-time-next-visible"] = "Tue, 01 Jan 2030 00:01:00 GMT"
            else:
                self.assertEqual(request.method, "DELETE")
                self.assertEqual(params["popreceipt"], [f"renewed-{self.delivery}"])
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
