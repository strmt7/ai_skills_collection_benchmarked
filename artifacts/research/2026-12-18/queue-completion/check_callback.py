"""Replay the synchronous callback contract without contacting a live queue."""

import inspect
import json
import runpy
import sys

from azure.storage.queue import QueueClient, QueueMessage


def exercise(helper, fixture, kind):
    events = []
    pending = []

    class Transport(fixture["LocalTransport"]):
        def send(self, request, **kwargs):
            events.append(request.method)
            if request.method == "DELETE":
                return fixture["Reply"](request, 204, {})
            return super().send(request, **kwargs)

    async def deferred():
        events.append("effect")

    def commit(message):
        if kind == "deferred":
            pending.append(deferred())
            return pending[0]
        if kind == "false":
            return False
        events.append("effect")
        return None

    with QueueClient(
        "https://sample.queue.core.windows.net",
        "jobs",
        credential=fixture["FixtureIdentity"](),
        transport=Transport(),
        retry_total=0,
    ) as client:
        item = QueueMessage(id="task", content="work", pop_receipt="initial")
        try:
            helper(client, item, commit, visibility_seconds=60)
        except TypeError:
            events.append("rejected")
        if pending:
            events.append(inspect.getcoroutinestate(pending[0]))
            pending[0].close()
    return events


def main():
    helper = runpy.run_path(sys.argv[1])["process_received"]
    fixture = runpy.run_path(sys.argv[2])
    expected = {
        "deferred": ["PUT", "rejected", "CORO_CLOSED"],
        "false": ["PUT", "rejected"],
        "durable": ["PUT", "effect", "DELETE"],
    }
    observed = {kind: exercise(helper, fixture, kind) for kind in expected}
    print(json.dumps(observed, sort_keys=True))
    return int(observed != expected)


if __name__ == "__main__":
    raise SystemExit(main())
