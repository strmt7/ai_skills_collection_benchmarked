"""Replay the installed helpers without contacting Azure or invoking an agent."""

import importlib.util
import json
import runpy
import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import create_autospec

from azure.core.paging import ItemPaged
from azure.storage.blob import ContainerClient, StorageStreamDownloader
from azure.storage.filedatalake import DataLakeFileClient
from azure.storage.fileshare import DirectoryProperties, FileProperties, ShareDirectoryClient
from azure.storage.queue import QueueClient, QueueMessage


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def rejects(error, operation, *args, **kwargs):
    try:
        operation(*args, **kwargs)
    except error:
        return
    raise AssertionError(f"Expected {error.__name__}")


def blobs(copy):
    for payload in (b"", b"head\x00tail"):
        container = create_autospec(ContainerClient, instance=True)
        stream = create_autospec(StorageStreamDownloader, instance=True)
        container.download_blob.return_value = stream
        stream.readinto.side_effect = lambda out, data=payload: out.write(data)
        with BytesIO() as sink:
            require(copy(container, "a/b", sink) == len(payload), "length")
            container.download_blob.assert_called_once_with("a/b")
            require(sink.getvalue() == payload, "binary output")
            stream.readinto.side_effect = OSError("interrupted")
            rejects(OSError, copy, container, "other", sink)


def lake(append):
    file = create_autospec(DataLakeFileClient, instance=True)
    data = bytearray(b"start")
    events = []

    def stage(data, offset, length):
        require(length == len(data), "encoded length")
        events.append((offset, data))

    file.append_data.side_effect = stage
    rejects(ValueError, append, file, -1, [])
    rejects(TypeError, append, file, 5, ["text"])
    require(append(file, len(data), [b""]) == 5, "empty input")
    file.append_data.assert_not_called()
    file.flush_data.assert_not_called()
    end = append(file, 5, iter(["é".encode(), b"", b"\x00"]))
    require(events == [(5, b"\xc3\xa9"), (7, b"\x00")] and end == 8, "byte positions")
    file.flush_data.assert_called_once_with(8)

    file.reset_mock()
    file.append_data.side_effect = [None, OSError("later chunk")]
    rejects(OSError, append, file, 8, [b"x", b"y"])
    file.flush_data.assert_not_called()
    file.append_data.side_effect = None
    file.flush_data.side_effect = TimeoutError("unknown result")
    rejects(TimeoutError, append, file, 8, [b"x"])


def files(names):
    directory = create_autospec(ShareDirectoryClient, instance=True)
    child = DirectoryProperties()
    child.name = "subdirectory"
    first, last = FileProperties(), FileProperties()
    first.name, last.name = "one.txt", "two.txt"
    pages = {None: ("more", [first, child]), "more": ("end", []), "end": (None, [last])}

    def fetch(token):
        page = pages[token]
        if isinstance(page, Exception):
            raise page
        return page

    directory.list_directories_and_files.side_effect = lambda: ItemPaged(fetch, lambda page: page)
    require(list(names(directory)) == ["one.txt", "two.txt"], "listing")
    pages["end"] = OSError("interrupted")
    iterator = names(directory)
    require(next(iterator) == "one.txt", "first page")
    rejects(OSError, next, iterator)
    pages[None] = (None, [])
    require(list(names(directory)) == [], "empty directory")


def queues(process):
    source = Path(__file__).resolve().parent.parent / "storage-contracts/check_storage.py"
    spec = importlib.util.spec_from_file_location("fixture", source)
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    events = []
    committed = set()

    class Transport(fixture.LocalTransport):
        failure = None

        def send(self, request, **kwargs):
            events.append(request.method)
            if self.failure == request.method:
                raise TimeoutError("service outcome unknown")
            if request.method == "DELETE":
                receipt = fixture.parse_qs(fixture.urlsplit(request.url).query)["popreceipt"]
                require(receipt == [f"step-{self.updates}"], "latest receipt")
                return fixture.Reply(request, 204, {})
            return super().send(request, **kwargs)

    def commit(current):
        events.append("commit")
        if current.content not in committed:
            committed.add(current.content)
            events.append("effect")

    transport = Transport()
    with QueueClient(
        "https://sample.queue.core.windows.net",
        "jobs",
        credential=fixture.FixtureIdentity(),
        transport=transport,
        retry_total=0,
    ) as client:
        item = QueueMessage(id="task", content="work", pop_receipt="initial")
        rejects(ValueError, process, client, item, commit, visibility_seconds=0)
        require(not events, "invalid timeout")
        transport.failure = "PUT"
        rejects(TimeoutError, process, client, item, commit, visibility_seconds=60)
        require(events == ["PUT"], "failed renewal")
        events.clear()
        transport.failure = None

        def failed_commit(current):
            events.append("failed")
            raise RuntimeError("work failed")

        rejects(RuntimeError, process, client, item, failed_commit, visibility_seconds=60)
        require(events == ["PUT", "failed"], "premature delete")
        events.clear()
        transport.failure = "DELETE"
        rejects(TimeoutError, process, client, item, commit, visibility_seconds=60)
        require(events == ["PUT", "commit", "effect", "DELETE"], "ambiguous delete")
        transport.failure = None
        retry = QueueMessage(id="task", content="work", pop_receipt="redelivered")
        process(client, retry, commit, visibility_seconds=60)
        require(events[4:] == ["PUT", "commit", "DELETE"], "duplicate effect")


def run(root):
    checks = [
        ("azure-blob-download", "download", "copy_blob", blobs),
        ("azure-datalake-append", "append", "append_chunks", lake),
        ("azure-files-directory", "listing", "file_names", files),
        ("azure-queue-processing", "process", "process_received", queues),
    ]
    for package, module, function, test in checks:
        scope = runpy.run_path(str(root / package / "examples" / (module + ".py")))
        test(scope[function])
    return [name for name, *_ in checks]


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]))))
