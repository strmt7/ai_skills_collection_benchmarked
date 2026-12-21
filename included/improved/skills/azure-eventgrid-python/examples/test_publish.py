"""Offline SDK checks. Run with python -B -m unittest discover -s examples."""

import json
import unittest
from dataclasses import replace
from datetime import datetime
from io import BytesIO
from unittest.mock import patch
from urllib.parse import urlsplit

from azure.core.credentials import AccessToken
from azure.core.exceptions import HttpResponseError
from azure.eventgrid import EventGridPublisherClient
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

    def test_preserve_json_types_on_both_routes(self):
        data = {"nested": [{"item": "茶", "quantity": 0, "paid": False, "fee": 0.25, "note": None}], "empty": {}}
        expected = json.dumps(data, sort_keys=True, allow_nan=False)
        row = replace(self.row, data=data)
        for topic in (None, "orders"):
            with self.subTest(topic=topic):
                endpoint = self.endpoint if topic else self.endpoint + "/api/events"
                publish_batch(endpoint, self.credential, [row], namespace_topic=topic)
                (request,) = self.sent
                self.sent.clear()
                if not isinstance(request.body, (bytes, str)):
                    self.fail("Expected serialized JSON")
                (event,) = json.loads(request.body)
                self.assertEqual(json.dumps(event["data"], sort_keys=True, allow_nan=False), expected)

    def test_snapshot_is_independent_of_nested_outbox_objects(self):
        send = EventGridPublisherClient.send
        items = [{"quantity": 2}]
        row = replace(self.row, data={"items": items})

        def mutate_before_send(client, events):
            items[0]["quantity"] = 0
            items.clear()
            return send(client, events)

        with patch.object(EventGridPublisherClient, "send", mutate_before_send):
            publish_batch(self.endpoint, self.credential, [row], namespace_topic="orders")
        (request,) = self.sent
        if not isinstance(request.body, (bytes, str)):
            self.fail("Expected serialized JSON")
        (event,) = json.loads(request.body)
        self.assertEqual(event["data"], {"items": [{"quantity": 2}]})
        self.assertEqual(items, [])

    def test_invalid_second_payload_prevents_publication(self):
        cycle = []
        cycle.append(cycle)
        for topic in (None, "orders"):
            endpoint = self.endpoint if topic else self.endpoint + "/api/events"
            for index, value in enumerate(
                (
                    {1: "first", "1": "second"},
                    ("a", "b"),
                    self.when,
                    b"bytes",
                    float("nan"),
                    float("inf"),
                    float("-inf"),
                    "\ud800",
                    {"\udfff": 1},
                    cycle,
                )
            ):
                with self.subTest(topic=topic, case=index):
                    row = replace(self.row, event_id="43", data={"items": [value]})
                    with self.assertRaises(ValueError):
                        publish_batch(endpoint, self.credential, [self.row, row], namespace_topic=topic)
                    self.assertFalse(self.sent)

    def test_rejection_reaches_caller(self):
        self.status = 400
        with self.assertRaises(HttpResponseError):
            publish_batch(self.endpoint, self.credential, [self.row], namespace_topic="orders")
        self.assertEqual(len(self.sent), 1)
