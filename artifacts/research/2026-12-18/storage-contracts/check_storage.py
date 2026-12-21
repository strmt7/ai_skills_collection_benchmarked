"""Replay selected public SDK operations without opening a network connection."""

import json
from importlib.metadata import version
from urllib.parse import parse_qs, unquote, urlsplit

from azure.core.credentials import AccessToken
from azure.core.pipeline.transport import HttpResponse, HttpTransport
from azure.core.utils import CaseInsensitiveDict
from azure.storage.blob import ContainerClient
from azure.storage.filedatalake import DataLakeFileClient
from azure.storage.fileshare import ShareServiceClient
from azure.storage.queue import QueueClient, QueueMessage


class FixtureIdentity:
    def get_token(self, *args, **kwargs):
        return AccessToken("fixture", 4102444800)


class Reply(HttpResponse):
    def __init__(self, request, status, headers):
        super().__init__(request, None)
        self.status_code = status
        self.headers = CaseInsensitiveDict(headers)

    def body(self):
        return b""


class RequestObserved(Exception):
    """Stop after request construction, before interpreting a cloud response."""


class LocalTransport(HttpTransport):
    def __init__(self):
        self.calls = []
        self.updates = 0

    def open(self):
        pass

    def close(self):
        pass

    def __exit__(self, *args):
        self.close()

    def send(self, request, **kwargs):
        url = urlsplit(request.url)
        query = parse_qs(url.query)
        call = {"method": request.method, "path": unquote(url.path)}
        for name in ("action", "position", "popreceipt", "visibilitytimeout"):
            if name in query:
                call[name] = query[name]
        self.calls.append(call)
        if url.hostname == "sample.queue.core.windows.net" and request.method == "PUT":
            self.updates += 1
            return Reply(
                request,
                204,
                {
                    "x-ms-popreceipt": f"step-{self.updates}",
                    "x-ms-time-next-visible": "Tue, 01 Jan 2030 00:00:00 GMT",
                },
            )
        raise RequestObserved


def stop_at_request(operation, *args, **kwargs):
    try:
        operation(*args, **kwargs)
    except RequestObserved:
        return
    raise AssertionError("Expected the operation to reach the local transport")


def require(ok, label):
    if not ok:
        raise AssertionError(label)


def run():
    target = LocalTransport()
    options = dict(transport=target, credential=FixtureIdentity(), retry_total=0)
    with ContainerClient("https://sample.blob.core.windows.net", "samples", **options) as container:
        stop_at_request(container.download_blob, "sample.txt")
        require(target.calls[-1] == {"method": "GET", "path": "/samples/sample.txt"}, "container download")

    with DataLakeFileClient("https://sample.dfs.core.windows.net", "samples", "log.txt", **options) as file:
        offset = 0
        for data in ("hello", "é"):
            chunk = data.encode("utf-8")
            stop_at_request(file.append_data, data=chunk, offset=offset, length=len(chunk))
            offset += len(chunk)
        stop_at_request(file.flush_data, offset)
        require([c["position"] for c in target.calls[-3:]] == [["0"], ["5"], ["7"]], "byte offsets")
        require([c["action"] for c in target.calls[-3:]] == [["append"], ["append"], ["flush"]], "flush order")

    before = len(target.calls)
    try:
        with ShareServiceClient("https://sample.file.core.windows.net", **options):
            raise AssertionError("Unexpected constructor success")
    except ValueError as exc:
        require("token_intent" in str(exc), "constructor rejected an unrelated argument")
    require(len(target.calls) == before, "constructor issued a request")

    with QueueClient("https://sample.queue.core.windows.net", "jobs", **options) as queue:
        message = QueueMessage(id="task", content="work", pop_receipt="initial")
        refreshed = queue.update_message(message, visibility_timeout=60)
        require(message.pop_receipt == "initial" and refreshed.pop_receipt == "step-1", "update result")
        latest = queue.update_message(refreshed, content="done", visibility_timeout=60)
        stop_at_request(queue.delete_message, latest)
        require([c["popreceipt"] for c in target.calls[-3:]] == [["initial"], ["step-1"], ["step-2"]], "receipt order")
        stop_at_request(queue.delete_message, message)
        require(target.calls[-1]["popreceipt"] == ["initial"], "reused original")
        queue.update_message(message, content="retry", visibility_timeout=60)
        require(target.calls[-1]["popreceipt"] == ["initial"], "stale second update")
        require([c["method"] for c in target.calls[-5:]] == ["PUT", "PUT", "DELETE", "DELETE", "PUT"], "operations")

    return {
        "versions": {
            name: version("azure-storage-" + name) for name in ("blob", "file-datalake", "file-share", "queue")
        },
        "share_missing_intent_rejected": True,
        "requests": target.calls,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
