"""Exercise SDK serialization using a scripted, in-memory transport. No store or account is used."""

from __future__ import annotations

import inspect
import json
from urllib.parse import parse_qs, urlsplit

from azure.appconfiguration import AzureAppConfigurationClient, ConfigurationSettingsFilter
from azure.core.credentials import AccessToken
from azure.core.exceptions import HttpResponseError
from azure.core.pipeline.transport import HttpResponse, HttpTransport
from settings import refresh, replace_text


class LocalIdentity:
    def get_token(self, *args, **kwargs):
        return AccessToken("fixture", 4102444800)


class Reply(HttpResponse):
    def __init__(self, request, status, value):
        super().__init__(request, None)
        self.status_code = status
        self.reason = str(status)
        self.headers = {"Content-Type": "application/json"}
        self.content_type = "application/json"
        self.payload = json.dumps(value).encode() if value is not None else b""

    def json(self):
        return json.loads(self.payload)

    def body(self):
        return self.payload


class Script(HttpTransport):
    def __init__(self):
        self.steps = []

    def open(self):
        pass

    def close(self):
        pass

    def __exit__(self, *args):
        self.close()

    def send(self, request, **kwargs):
        method, label, match, status, reply = self.steps.pop(0)
        url = urlsplit(request.url)
        assert request.method == method and url.path == "/kv/ui.title"
        assert parse_qs(url.query, keep_blank_values=True).get("label") == ([label] if label else None)
        assert request.headers.get("If-Match") == (match if method == "PUT" else None)
        assert request.headers.get("If-None-Match") == (match if method == "GET" else None)
        if method == "PUT":
            body = json.loads(request.body)
            assert body["value"] == "new" and body["content_type"] == "text/plain"
            assert body["tags"] == {"team": label or "docs"}
        return Reply(request, status, reply)


def check(label):
    old = {
        "key": "ui.title",
        "label": label,
        "etag": "v1",
        "content_type": "text/plain",
        "tags": {"team": label or "docs"},
        "value": label or "old",
    }
    new = {**old, "etag": "v2", "value": "new"}
    transport = Script()
    with AzureAppConfigurationClient(
        "https://store.invalid", LocalIdentity(), transport=transport, retry_total=0
    ) as client:
        transport.steps.append(("GET", label, None, 200, old))
        current = client.get_configuration_setting(key=old["key"], label=label)
        assert current.etag == "v1" and current.label == label
        transport.steps.append(("GET", label, '"v1"', 304, None))
        assert refresh(client, current) is current
        transport.steps.append(("GET", label, '"v1"', 200, new))
        assert refresh(client, current).value == "new"
        transport.steps.append(("PUT", label, '"v1"', 200, new))
        saved = replace_text(client, current, "new")
        assert saved.etag == "v2" and saved.value == "new"
        transport.steps.append(("GET", label, '"v1"', 200, {**new, "content_type": "application/json"}))
        try:
            refresh(client, current)
        except ValueError as error:
            assert "text/plain" in str(error)
        else:
            raise AssertionError("Unexpected content type accepted")
        for status in (404, 409, 412):
            method = "GET" if status == 404 else "PUT"
            transport.steps.append((method, label, '"v1"', status, {"error": {"code": str(status)}}))
            try:
                if method == "GET":
                    refresh(client, current)
                else:
                    replace_text(client, current, "new")
            except HttpResponseError as error:
                assert error.status_code == status
            else:
                raise AssertionError("Unexpected success")
            assert current.etag == "v1" and current.value == (label or "old")
        for etag, kind in [(None, "text/plain"), ("*", "text/plain"), (" ", "text/plain"), ("v1", "application/json")]:
            invalid = type(current)(**{**old, "etag": etag, "content_type": kind})
            try:
                replace_text(client, invalid, "new")
            except ValueError:
                pass
            else:
                raise AssertionError("Expected local rejection")
        assert not transport.steps


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for this check")
    inspect.signature(AzureAppConfigurationClient.begin_create_snapshot).bind(
        object(), name="review", filters=[ConfigurationSettingsFilter(key="ui.*", label="preview")]
    )
    for sample in (None, "preview"):
        check(sample)
    print("Both label cases passed")
