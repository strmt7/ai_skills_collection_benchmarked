"""Offline SDK checks. Run with python -B -m unittest discover -s examples."""

import json
import unittest
from datetime import datetime
from io import BytesIO
from unittest.mock import patch
from urllib.parse import urlsplit

from azure.core.credentials import AccessToken
from azure.core.exceptions import HttpResponseError
from publish import Record, publish_batch
from requests import PreparedRequest, Response, Session


class OfflineCredential:
    def get_token(self, *scopes: str, **kwargs: object) -> AccessToken:
        return AccessToken("offline", 0)


class PublishingTests(unittest.TestCase):
    def setUp(self):
        self.sent: list[PreparedRequest] = []
        self.status = 200
        self.credential = OfflineCredential()
        self.endpoint = "https://unit.invalid"
        self.when = datetime.fromisoformat("2026-01-02T03:04:05+02:00")
        self.row = Record("/orders", "42", "OrderPlaced", self.when, {"item": "tea"})

        def capture(session, request, **kwargs):
            self.sent.append(request)
            response = Response()
            response.request = request
            response.url = request.url
            response.status_code = self.status
            response.raw = BytesIO(b"{}")
            response._content = b"{}"
            return response

        self.enterContext(patch.object(Session, "send", capture))

    def test_namespace_retry_preserves_identity_and_time(self):
        for _ in range(2):
            publish_batch(self.endpoint, self.credential, [self.row], namespace_topic="orders")
        self.assertEqual(len(self.sent), 2)
        for request in self.sent:
            self.assertEqual(request.method, "POST")
            self.assertEqual(urlsplit(request.url).path, "/topics/orders:publish")
            self.assertIn("application/cloudevents-batch+json", request.headers["Content-Type"])
            if not isinstance(request.body, (bytes, str)):
                self.fail("Expected serialized JSON")
            (event,) = json.loads(request.body)
            self.assertEqual((event["source"], event["id"], event["type"]), ("/orders", "42", "OrderPlaced"))
            self.assertEqual(datetime.fromisoformat(event["time"]), self.when)
            self.assertEqual(event["data"], {"item": "tea"})

    def test_custom_topic_distinguishes_sources(self):
        other = Record("/returns", "42", "OrderReturned", self.when, {})
        publish_batch(self.endpoint + "/api/events", self.credential, [self.row, other])
        (request,) = self.sent
        self.assertEqual(urlsplit(request.url).path, "/api/events")
        if not isinstance(request.body, (bytes, str)):
            self.fail("Expected serialized JSON")
        self.assertEqual([item["source"] for item in json.loads(request.body)], ["/orders", "/returns"])

    def test_validate_entire_batch_before_send(self):
        publish_batch(self.endpoint, self.credential, [])
        with self.assertRaisesRegex(ValueError, "namespace"):
            publish_batch(self.endpoint, self.credential, [self.row], namespace_topic=" ")
        for invalid in (
            self.row,
            Record("/orders", " ", "OrderPlaced", self.when, {}),
            Record("/orders", "43", "OrderPlaced", self.when.replace(tzinfo=None), {}),
        ):
            with self.assertRaises(ValueError):
                publish_batch(self.endpoint, self.credential, [self.row, invalid])
        self.assertFalse(self.sent)

    def test_rejection_reaches_caller(self):
        self.status = 400
        with self.assertRaises(HttpResponseError):
            publish_batch(self.endpoint, self.credential, [self.row], namespace_topic="orders")
        self.assertEqual(len(self.sent), 1)
