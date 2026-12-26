"""Exercise the async queue client through its SDK pipeline without an Azure account."""

import asyncio
import runpy
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from azure.core.credentials import AccessToken
from azure.core.pipeline.transport import AsyncHttpResponse, AsyncHttpTransport
from azure.core.utils import CaseInsensitiveDict
from azure.storage.queue import QueueMessage
from azure.storage.queue.aio import QueueClient

EXAMPLE = Path.cwd() / "included/improved/skills/azure-queue-processing/examples/process_async.py"
process_received = runpy.run_path(str(EXAMPLE))["process_received"]


class OfflineIdentity:
    async def get_token(self, *args, **kwargs):
        return AccessToken("fixture", 4102444800)


class Reply(AsyncHttpResponse):
    def body(self):
        return b""


class QueueTransport(AsyncHttpTransport):
    def __init__(self):
        self.events = []
        self.failure = None
        self.receipt: str | None = "renewed"
        self.closed = False

    async def open(self):
        pass

    async def close(self):
        self.closed = True

    async def __aexit__(self, *args):
        await self.close()

    async def send(self, request, **kwargs):
        uri = urlsplit(request.url)
        params = parse_qs(uri.query)
        self.events.append((request.method, uri.path, params.get("popreceipt"), params.get("visibilitytimeout")))
        if request.method == self.failure:
            raise RuntimeError("offline transport failure")
        response = Reply(request, None)
        response.status_code = 204
        response.headers = CaseInsensitiveDict()
        if request.method == "PUT":
            response.headers["x-ms-time-next-visible"] = "Tue, 01 Jan 2030 00:01:00 GMT"
            if self.receipt is not None:
                response.headers["x-ms-popreceipt"] = self.receipt
        return response


RENEW = ("PUT", "/jobs/messages/task", ["original"], ["60"])
DELETE = ("DELETE", "/jobs/messages/task", ["renewed"], None)


class AsyncQueue(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.transport = QueueTransport()
        self.events = self.transport.events
        self.message = QueueMessage(id="task", content="work", pop_receipt="original")
        self.addCleanup(self.assert_closed)
        self.queue = await self.enterAsyncContext(
            QueueClient(
                "https://queue.invalid", "jobs", credential=OfflineIdentity(), transport=self.transport, retry_total=0
            )
        )

    def assert_closed(self):
        self.assertTrue(self.transport.closed)

    async def deliver(self, commit, seconds=60):
        await process_received(self.queue, self.message, commit, visibility_seconds=seconds)

    async def commit(self, message):
        self.assertEqual(message.content, "work")
        self.assertEqual(message.pop_receipt, "renewed")
        message.id = "changed"
        message.pop_receipt = "changed"
        await asyncio.sleep(0)
        self.events.append("effect")

    async def test_delete_uses_renewed_identity_after_write(self):
        await self.deliver(self.commit)
        self.assertEqual(self.events, [RENEW, "effect", DELETE])

    async def test_failed_renewal_never_starts_work(self):
        self.transport.failure = "PUT"
        with self.assertRaisesRegex(RuntimeError, "transport failure"):
            await self.deliver(self.commit)
        self.assertEqual(self.events, [RENEW])

    async def test_incomplete_renewal_never_starts_work(self):
        self.transport.receipt = None
        with self.assertRaises(ValueError):
            await self.deliver(self.commit)
        self.assertEqual(self.events, [RENEW])

    async def test_failed_write_never_deletes(self):
        async def fail(message):
            raise LookupError("write rejected")

        with self.assertRaises(LookupError):
            await self.deliver(fail)
        self.assertEqual(self.events, [RENEW])

    async def test_cancelled_write_never_deletes(self):
        started = asyncio.Event()

        async def pending(message):
            started.set()
            await asyncio.Event().wait()

        task = asyncio.create_task(self.deliver(pending))
        try:
            await asyncio.wait_for(started.wait(), timeout=3)
            self.assertEqual(self.events, [RENEW])
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertEqual(self.events, [RENEW])

    async def test_failed_acknowledgement_preserves_error(self):
        self.transport.failure = "DELETE"
        with self.assertRaisesRegex(RuntimeError, "transport failure"):
            await self.deliver(self.commit)
        self.assertEqual(self.events, [RENEW, "effect", DELETE])

    async def test_incomplete_callback_results_never_delete(self):
        async def deferred(message):
            return self.commit(message)

        async def rejected(message):
            return False

        for callback in (deferred, rejected):
            with self.assertRaises(TypeError):
                await self.deliver(callback)
        self.assertEqual(self.events, [RENEW, RENEW])

    async def test_invalid_seconds_never_contact_transport(self):
        for seconds in (False, True, 0, -1, 0.5):
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                await self.deliver(self.commit, seconds)
        self.assertEqual(self.events, [])
