"""Run from the checkout with table-writes dependencies and an isolated Azurite install."""

import base64
import json
import os
import re
import runpy
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from azure.core.credentials import AzureNamedKeyCredential
from azure.core.exceptions import HttpResponseError
from azure.data.tables import TableClient, UpdateMode

set_quantity = runpy.run_path("included/improved/skills/azure-table-writes/examples/quantity.py")["set_quantity"]


def exercise(table):
    table.create_table()
    keys = {"PartitionKey": "sales", "RowKey": "order-001"}
    original = dict(keys, product="Widget", quantity=2)
    table.create_entity(original)

    def read():
        return table.get_entity("sales", "order-001")

    first, second = read(), read()
    if first != original or first.metadata["etag"] != second.metadata["etag"]:
        raise AssertionError("Readers did not start at the same version")
    set_quantity(table, first, 3)
    current = read()
    if current != dict(original, quantity=3) or current.metadata["etag"] == first.metadata["etag"]:
        raise AssertionError("Partial update did not preserve product and advance the version")

    def rejected(row, expected):
        try:
            set_quantity(table, row, 4)
        except HttpResponseError as exc:
            if exc.status_code != expected:
                raise
            return type(exc).__name__
        raise AssertionError("Unexpected write success")

    stale = rejected(second, 412)
    if read() != current:
        raise AssertionError("Stale write changed the winner")
    table.update_entity(dict(keys, product="Revised"), mode=UpdateMode.MERGE)
    other_field = rejected(current, 412)
    latest = read()
    if latest != dict(original, product="Revised", quantity=3):
        raise AssertionError("A conflict on another field changed the row")
    table.delete_entity("sales", "order-001")
    absent = rejected(latest, 404)
    if list(table.list_entities()):
        raise AssertionError("Update recreated a deleted row")
    table.upsert_entity(original)
    patch = dict(keys, quantity=5)
    table.upsert_entity(patch)
    merged = dict(read())
    table.upsert_entity(patch, mode=UpdateMode.REPLACE)
    replaced = dict(read())
    if merged != dict(original, quantity=5) or replaced != patch:
        raise AssertionError("Upsert property retention differed")
    return dict(
        stale_412=stale,
        other_field_412=other_field,
        missing_404=absent,
        winner=dict(current),
        merged=merged,
        replaced=replaced,
    )


def main():
    azurite = Path(sys.argv[1]).resolve(strict=True)
    package = json.loads((azurite.parents[3] / "package.json").read_bytes())
    if (package["name"], package["version"]) != ("azurite", "3.38.0"):
        raise ValueError("Expected the Azurite 3.38.0 table entrypoint")
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP") if k in os.environ}
    key = base64.b64encode(secrets.token_bytes(32)).decode()
    env["AZURITE_ACCOUNTS"] = "localtest:" + key
    cmd = [
        "node",
        str(azurite),
        "--tableHost",
        "127.0.0.1",
        "--tablePort",
        "0",
        "--inMemoryPersistence",
        "--disableTelemetry",
        "--silent",
    ]
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "startup.log"
        with (
            log.open("wb") as stream,
            subprocess.Popen(cmd, cwd=tmp, env=env, stdout=stream, stderr=subprocess.STDOUT) as server,
        ):
            try:
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline and server.poll() is None:
                    match = re.search(rb"successfully listens on (http://127\.0\.0\.1:[1-9]\d*)\r?\n", log.read_bytes())
                    if match:
                        break
                    time.sleep(0.05)
                else:
                    raise RuntimeError("No loopback Table endpoint")
                endpoint = match[1].decode() + "/localtest"
                credential = AzureNamedKeyCredential("localtest", key)
                with TableClient(
                    endpoint,
                    "Inventory",
                    credential=credential,
                    retry_total=0,
                    connection_timeout=3,
                    read_timeout=4,
                    use_env_settings=False,
                ) as table:
                    print(json.dumps(exercise(table), indent=2, sort_keys=True))
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


if __name__ == "__main__":
    main()
