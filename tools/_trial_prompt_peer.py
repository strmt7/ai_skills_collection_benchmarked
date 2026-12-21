"""Capture the native CLI prompt with a credential-free, scripted loopback peer."""

from __future__ import annotations

import json
import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, cast

from _trial_transcript import strict_json

MAX_REQUEST_BYTES = 1024**2
CREDENTIAL_HEADERS = ("Authorization", "Proxy-Authorization", "X-Api-Key", "ChatGPT-Account-ID")


def _scripted_response(model: str) -> bytes:
    part = {"type": "output_text", "text": "Scripted prompt control complete.", "annotations": [], "logprobs": []}
    message = {
        "type": "message",
        "id": "msg_context_control",
        "role": "assistant",
        "status": "completed",
        "content": [part],
    }
    response = {
        "id": "resp_context_control",
        "object": "response",
        "model": model,
        "created_at": 0,
        "status": "in_progress",
        "error": None,
        "incomplete_details": None,
        "output": [],
        "usage": None,
    }
    events: list[tuple[str, dict[str, Any]]] = [
        ("response.created", {"response": response}),
        (
            "response.output_item.added",
            {"output_index": 0, "item": {**message, "status": "in_progress", "content": []}},
        ),
        (
            "response.content_part.added",
            {"item_id": message["id"], "output_index": 0, "content_index": 0, "part": {**part, "text": ""}},
        ),
        (
            "response.output_text.delta",
            {"item_id": message["id"], "output_index": 0, "content_index": 0, "delta": part["text"], "logprobs": []},
        ),
        ("response.output_item.done", {"output_index": 0, "item": message}),
        ("response.completed", {"response": {**response, "status": "completed", "output": [message]}}),
    ]
    return "".join(
        f"event: {kind}\ndata: {json.dumps({'type': kind, 'sequence_number': index, **data})}\n\n"
        for index, (kind, data) in enumerate(events)
    ).encode("utf-8")


class PromptPeer(HTTPServer):
    """Capture a single prompt, or a prompt and one scripted tool return."""

    allow_reuse_address = False

    def __init__(self, model: str, *, tool_reply: bytes | None = None) -> None:
        self.model = model
        self.requests: list[bytes] = []
        self.rejected = 0
        final = _scripted_response(model)
        self.responses = (final,) if tool_reply is None else (tool_reply, final)
        super().__init__(("127.0.0.1", 0), _PromptRequest)

    @property
    def request(self) -> bytes | None:
        return self.requests[0] if self.requests else None

    @property
    def endpoint(self) -> str:
        """Return the private provider base URL."""
        return f"http://127.0.0.1:{self.server_address[1]}/v1"

    def get_request(self) -> tuple[socket.socket, Any]:
        """Bound reads from each accepted local client."""
        connection, address = super().get_request()
        connection.settimeout(5)
        return connection, address


class _PromptRequest(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def do_GET(self) -> None:
        peer = cast("PromptPeer", self.server)
        peer.rejected += 1
        self.send_error(405)

    def do_POST(self) -> None:
        peer = cast("PromptPeer", self.server)
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if "Transfer-Encoding" in self.headers or len(lengths) != 1:
                raise ValueError("Expected one fixed-length prompt request")
            length = lengths[0]
            if not length.isascii() or not length.isdecimal() or not 0 < (size := int(length)) <= MAX_REQUEST_BYTES:
                raise ValueError("Invalid prompt request size")

            # Closing with unread bytes can abort the connection before the client receives its 400.
            # Consume only a bounded frame. Never decode or record a rejected request.
            raw = self.rfile.read(size)
            if (
                len(raw) != size
                or self.path != "/v1/responses"
                or len(peer.requests) >= len(peer.responses)
                or any(name in self.headers for name in CREDENTIAL_HEADERS)
                or self.headers.get("Content-Encoding") not in (None, "identity")
            ):
                raise ValueError("Unexpected prompt fixture request")
            body = strict_json(raw.decode("utf-8"))
            if (
                not isinstance(body, dict)
                or body.get("model") != peer.model
                or body.get("stream") is not True
                or not isinstance(body.get("input"), list)
            ):
                raise ValueError("Unexpected prompt request envelope")
        except (OSError, ValueError):
            peer.rejected += 1
            self.send_error(400)
            return
        response = peer.responses[len(peer.requests)]
        peer.requests.append(raw)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(response)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(response)
        self.close_connection = True


@contextmanager
def prompt_peer(model: str, *, tool_reply: bytes | None = None) -> Iterator[PromptPeer]:
    """Start the bounded peer and wait for its listener to close."""
    with PromptPeer(model, tool_reply=tool_reply) as peer:
        worker = threading.Thread(target=peer.serve_forever, kwargs={"poll_interval": 0.05})
        worker.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            worker.join(timeout=8)
            if worker.is_alive():
                raise RuntimeError("The owned prompt fixture did not stop")
