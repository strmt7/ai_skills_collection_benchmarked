"""Check which message the SDK would delete after a callback edits its argument."""

import json
import runpy
import sys
from pathlib import Path

from azure.storage.queue import QueueClient, QueueMessage


def exercise(helper, fixture, mode):
    events = []

    class Transport(fixture["LocalTransport"]):
        def send(self, request, **kwargs):
            events.append(request.method)
            if request.method == "PUT" and mode == "missing":
                return fixture["Reply"](request, 204, {"x-ms-time-next-visible": "Tue, 01 Jan 2030 00:00:00 GMT"})
            try:
                return super().send(request, **kwargs)
            except fixture["RequestObserved"]:
                if request.method != "DELETE":
                    raise
                call = self.calls[-1]
                events.append("task" if call["path"] == "/jobs/messages/task" else "wrong-id")
                events.append("renewed" if call["popreceipt"] == ["step-1"] else "wrong-receipt")
                return fixture["Reply"](request, 204, {})

    def commit(message):
        events.append("effect")
        if mode == "mutated":
            message.id = "other"
            message.pop_receipt = "different"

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
        except ValueError:
            events.append("rejected")
    return events


if __name__ == "__main__":
    helper = runpy.run_path(sys.argv[1])["process_received"]
    fixture = runpy.run_path(sys.argv[2])

    callback = Path(sys.argv[2]).parent.parent / "queue-completion/check_callback.py"
    previous = runpy.run_path(str(callback))["exercise"]
    results = {kind: previous(helper, fixture, kind) for kind in ("deferred", "false", "durable")}
    results.update({mode: exercise(helper, fixture, mode) for mode in ("original", "mutated", "missing")})
    print(json.dumps(results, sort_keys=True))
