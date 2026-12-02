"""Exercise the maintained Cosmos CLI against two exact SDK wheels and a local transport."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from types import ModuleType
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "included/improved/skills/azure-cosmos-container/scripts/setup_cosmos_container.py"
ENDPOINT = "https://cosmos-fixture.invalid/"
COSMOS_SHA256 = "a33b796d055d1923b6dc7b6195aa1cfb5ae786dbc38771bb4ad702b0e5ec18db"
CORE_SHA256 = "522b4011e8180b1a3dcd2024396a4e7fe9ac37fb8597db47163d230b5efe892d"


def admit_sdk(cosmos: Path, core: Path) -> None:
    wheels = (cosmos.resolve(), core.resolve())
    for path, digest in zip(wheels, (COSMOS_SHA256, CORE_SHA256), strict=True):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"SDK wheel digest differs for {path.name}")
    if "azure" in sys.modules:
        raise ValueError("Run the control in a fresh Python process")
    sys.path[:0] = [str(path) for path in wheels]
    azure = ModuleType("azure")
    azure.__path__ = [f"{path}/azure" for path in wheels]
    sys.modules["azure"] = azure


def fixture_transport():
    from azure.core.pipeline.transport import HttpResponse, HttpTransport
    from azure.core.utils import CaseInsensitiveDict

    class Response(HttpResponse):
        def __init__(self, request, status, value):
            super().__init__(request, None)
            self.status_code = status
            self.content_type = "application/json"
            self.headers = CaseInsensitiveDict({"content-type": "application/json", "x-ms-activity-id": "fixture"})
            self.payload = json.dumps(value).encode()
            self.reason = {200: "OK", 201: "Created", 404: "Not Found"}[status]

        def body(self):
            return self.payload

    class Transport(HttpTransport):
        def __init__(self):
            self.receipts = []
            self.resources = {}
            self.closed = False

        def open(self):
            pass

        def close(self):
            self.closed = True

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.close()

        def send(self, request, **kwargs):
            url = urlsplit(request.url)
            assert url.hostname == "cosmos-fixture.invalid"
            method, path = request.method, url.path.rstrip("/")
            payload = json.loads(request.body) if request.body else None
            self.receipts.append(
                {
                    "method": method,
                    "path": path,
                    "body": payload,
                    "offer_throughput": request.headers.get("x-ms-offer-throughput"),
                }
            )
            if method == "GET" and not path:
                location = {"name": "Local", "databaseAccountEndpoint": ENDPOINT}
                return Response(
                    request,
                    200,
                    {
                        "id": "local",
                        "writableLocations": [location],
                        "readableLocations": [location],
                        "enableMultipleWriteLocations": False,
                        "consistencyPolicy": {"defaultConsistencyLevel": "Session"},
                    },
                )
            if method == "POST" and path in {"/dbs", "/dbs/demo/colls"}:
                identifier = payload["id"]
                target = f"{path}/{identifier}"
                value = {**payload, "_self": target.lstrip("/") + "/", "_rid": f"local-{identifier}"}
                self.resources[target] = value
                return Response(request, 201, value)
            if method == "GET":
                if path in self.resources:
                    return Response(request, 200, self.resources[path])
                return Response(request, 404, {"code": "NotFound", "message": "Fixture resource is absent"})
            raise AssertionError((method, path))

    return Transport()


def exercise(cli, transport) -> dict:
    def call(*args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            try:
                code = cli.main(list(args))
            except SystemExit as result:
                code = result.code
        return code, out.getvalue(), err.getvalue()

    base = ("--database", "demo", "--container", "orders", "--output", "json")
    creation = (
        "--partition-key",
        "tenant",
        "/day",
        "--ttl",
        "90",
        "--throughput",
        "400",
        "--exclude-paths",
        "/large/*",
        "/_etag/?",
        "--composite-index",
        "/tenant",
        "/day",
    )
    code, stdout, stderr = call(*base, *creation)
    assert code == 0 and not stderr
    report = json.loads(stdout)
    assert report["default_ttl"] == 90
    assert report["partition_kind"] == "MultiHash" and report["partition_key"] == ["/tenant", "/day"]
    posted = next(row for row in transport.receipts if row["method"] == "POST" and row["path"].endswith("/colls"))
    assert posted["offer_throughput"] == "400" and posted["body"]["defaultTtl"] == 90
    policy = posted["body"]["indexingPolicy"]
    assert policy["excludedPaths"] == [{"path": "/large/*"}, {"path": "/_etag/?"}]
    assert policy["compositeIndexes"] == [[{"path": path, "order": "ascending"} for path in ("/tenant", "/day")]]

    checkpoint = len(transport.receipts)
    assert call(*base, *creation) == (0, stdout, "")
    assert call(*base, "--info") == (0, stdout, "")
    code, out, error = call(*base, "--partition-key", "/tenant", "/day", "--ttl", "30")
    assert (code, out) == (1, "") and "different default TTL" in error
    code, out, error = call(*base, "--partition-key", "/unrelated")
    assert (code, out) == (1, "") and "different partition paths" in error
    assert all(row["method"] == "GET" for row in transport.receipts[checkpoint:])

    checkpoint = len(transport.receipts)
    code, out, error = call(
        "--database",
        "demo",
        "--container",
        "events",
        "--partition-key",
        "/event",
        "--ttl",
        "-1",
        "--serverless",
        "--output",
        "json",
    )
    assert code == 0 and not error and json.loads(out)["default_ttl"] == -1
    [posted] = [row for row in transport.receipts[checkpoint:] if row["method"] == "POST"]
    assert posted["offer_throughput"] is None and posted["body"]["partitionKey"]["kind"] == "Hash"

    checkpoint = len(transport.receipts)
    for options in (("--ttl", "0"), ("--throughput", "-1"), ("--throughput", "400", "--serverless")):
        code, out, error = call(*base, "--partition-key", "/tenant", *options)
        assert (code, out) == (2, "") and "error:" in error
    assert len(transport.receipts) == checkpoint
    code, out, error = call("--database", "demo", "--container", "missing", "--info", "--output", "json")
    assert (code, out) == (1, "") and "Fixture resource is absent" in error
    return report


def reproduce() -> dict:
    from azure.core.credentials import AccessToken
    from azure.cosmos import CosmosClient

    class LocalCredential:
        def get_token(self, *scopes, **kwargs):
            return AccessToken("local-fixture-token", 4_102_444_800)

    cli = ModuleType("fixture_cosmos_cli")
    exec(compile(SCRIPT.read_bytes(), str(SCRIPT), "exec"), cli.__dict__)
    transport = fixture_transport()
    client = CosmosClient(
        ENDPOINT, credential=LocalCredential(), transport=transport, enable_endpoint_discovery=False, retry_total=0
    )
    manager = client.client_connection._global_endpoint_manager

    @contextmanager
    def attached_client():
        yield client

    cli.__dict__["environment_client"] = attached_client
    try:
        # Join the pinned SDK's fixture-only start-up probes before counting operations.
        if manager._refresh_thread is not None:
            manager._refresh_thread.join(timeout=5)
            assert not manager._refresh_thread.is_alive()
        startup_requests = len(transport.receipts)
        result = exercise(cli, transport)
    finally:
        client.close()
        manager.executor.shutdown(wait=True)
    assert transport.closed
    return {
        "startup_requests": startup_requests,
        "native_cases": 8,
        "machine_output": result,
        "http_receipts": transport.receipts,
        "transport_closed": transport.closed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cosmos-wheel", type=Path, required=True)
    parser.add_argument("--core-wheel", type=Path, required=True)
    args = parser.parse_args()
    admit_sdk(args.cosmos_wheel, args.core_wheel)
    print(json.dumps(reproduce(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
