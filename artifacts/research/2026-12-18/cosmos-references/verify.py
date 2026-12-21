"""Replay the reviewed synchronous examples with a local SDK transport."""

import hashlib
import importlib.util
import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REFS = Path("included/improved/skills/azure-cosmos-container/references")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def examples():
    scope = {}
    for name, digest in {
        "partitioning.md": "c3d1a56e2c093be8831bf047a7c81d83d3e27e9e54ece89adc1f3657b3a8af11",
        "query-patterns.md": "9e93e47075fa081c8eeb4259d82f724e4b0c901b9de76a70e7b8fbcc41f2f2a6",
    }.items():
        source = (REFS / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(source).hexdigest() != digest:
            raise ValueError(f"Review changes in {name} before execution")
        for code in re.findall(rb"```python\n(.*?)```", source, re.S):
            exec(compile(code, name, "exec"), scope)
    return scope


def reject(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError("Expected validation failure")


def run(folder, version):
    sdk = load("sdk", HERE.parent / "cosmos-inspection/compare.py")
    sdk.run(folder, version)
    fixture = load("fixture", sdk.FIXTURE)
    from azure import cosmos
    from azure.core.credentials import AccessToken

    class Credential:
        def get_token(self, *args, **kwargs):
            return AccessToken("fixture", 4102444800)

    api = examples()
    assert dict(api["event_key"]) == {"paths": ["/tenant", "/day"], "kind": "MultiHash", "version": 2}
    reject(api["event_item"], "north", "e1", datetime(2026, 1, 1))
    event = api["event_item"]("north", "e1", datetime.fromisoformat("2026-01-01T01:00:00+02:00"))
    assert event["day"] == "2025-12-31" and json.loads(json.dumps(event)) == event
    transport = fixture.fixture_transport()
    send = transport.send
    calls = []
    response = None
    items = [{"id": key, "tenant": "north"} for key in ("a", "b")]

    def reply(request, **kwargs):
        nonlocal response
        if "/docs" not in request.url:
            result = send(request, **kwargs)
            response = type(result)
            return result
        headers = request.headers
        key = json.loads(headers["x-ms-documentdb-partitionkey"])
        token = headers.get("x-ms-continuation")
        calls.append([request.method, key, token])
        if request.method == "GET":
            assert key == ["north", "2025-12-31"] and request.url.rstrip("/").endswith("/docs/e1")
            return response(request, 200, event)
        assert key == ["north"]
        body = json.loads(request.body)
        if isinstance(body, list):
            assert [entry["resourceBody"] for entry in body] == items
            return response(request, 200, [{"statusCode": 201} for _ in items])
        assert body["parameters"] == [{"name": "@state", "value": "open"}]
        assert "@state" in body["query"] and token in (None, "next", "last")
        docs = [] if token == "next" else [{"id": "a" if token else "start", "state": "open"}]
        result = response(request, 200, {"Documents": docs, "_count": len(docs)})
        if token != "last":
            result.headers["x-ms-continuation"] = "last" if token else "next"
        return result

    transport.send = reply
    client = cosmos.CosmosClient(
        fixture.ENDPOINT, credential=Credential(), transport=transport, enable_endpoint_discovery=False, retry_total=0
    )
    manager = client.client_connection._global_endpoint_manager
    try:
        if manager._refresh_thread:
            manager._refresh_thread.join(10)
        db = client.create_database_if_not_exists(id="demo")
        box = db.create_container_if_not_exists(id="items", partition_key=cosmos.PartitionKey(path="/tenant"))
        events = db.create_container_if_not_exists(id="events", partition_key=api["event_key"])
        assert api["read_event"](events, event) == event
        first = next(api["read_pages"](box, "north", "open"))
        assert first == ([{"id": "start", "state": "open"}], "next")
        rest = list(api["read_pages"](box, "north", "open", first[1]))
        assert rest == [([{"id": "a", "state": "open"}], None)]
        for group in (
            [],
            items * 2,
            [{"tenant": "south", "id": "c"}],
            [{"tenant": "north"}],
            [{"tenant": "north", "id": str(i)} for i in range(101)],
        ):
            reject(api["create_group"], box, "north", group)
        assert len(calls) == 4
        assert len(api["create_group"](box, "north", items)) == 2
        assert len(calls) == 5
        return {"requests": calls, "event": event, "first": first, "resumed": rest, "rejected_groups": 5}
    finally:
        client.close()
        manager.executor.shutdown(wait=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    print(json.dumps(run(Path(sys.argv[1]), sys.argv[2]), indent=2))
