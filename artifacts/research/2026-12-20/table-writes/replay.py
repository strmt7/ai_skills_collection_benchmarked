"""Run from the checkout with the adjacent locked dependencies. No service access."""

import json
import runpy
from pathlib import Path

from azure.core.credentials import AccessToken
from azure.core.pipeline.transport import HttpTransport
from azure.data.tables import TableClient, TableEntity, UpdateMode

EXAMPLE = Path("included/improved/skills/azure-table-writes/examples/quantity.py")
set_quantity = runpy.run_path(str(EXAMPLE))["set_quantity"]


class Offline:
    def get_token(self, *args, **kwargs):
        return AccessToken("offline", 4102444800)


class Captured(Exception):
    """Stop at transport entry before any network I/O."""


class Capture(HttpTransport):
    def open(self):
        pass

    def close(self):
        pass

    def __exit__(self, *args):
        self.close()

    def send(self, request, **kwargs):
        raise Captured(request.method, request.headers.get("If-Match"), json.loads(request.body))


class ReadRow(TableEntity):
    def __init__(self, etag):
        super().__init__(PartitionKey="sales", RowKey="order-001", quantity=2, product="Widget")
        self.etag = etag

    @property
    def metadata(self):
        return {"etag": self.etag}


def observe(call, *args, **kwargs):
    try:
        call(*args, **kwargs)
    except Captured as request:
        method, condition, body = request.args
        fields = {k: v for k, v in body.items() if not k.endswith("@odata.type")}
        return {"method": method, "condition": condition, "fields": fields}
    raise AssertionError("Expected one request")


def main():
    data = {"PartitionKey": "sales", "RowKey": "order-001", "quantity": 3}
    version = '"row-v1"'
    row = ReadRow(version)
    with TableClient(
        "https://example.table.core.windows.net", "Inventory", credential=Offline(), transport=Capture()
    ) as table:
        observations = {
            "default_upsert": observe(table.upsert_entity, data),
            "replace_upsert": observe(table.upsert_entity, data, mode=UpdateMode.REPLACE),
            "replace_update": observe(table.update_entity, data, mode=UpdateMode.REPLACE),
            "conditional_example": observe(set_quantity, table, row, 3),
        }
        for invalid in (None, "", " ", "*", " * "):
            try:
                set_quantity(table, ReadRow(invalid), 3)
            except ValueError as exc:
                if "specific ETag" not in str(exc):
                    raise
            else:
                raise AssertionError("Accepted an invalid version")
    expected = {
        "default_upsert": ("PATCH", None),
        "replace_upsert": ("PUT", None),
        "replace_update": ("PUT", "*"),
        "conditional_example": ("PATCH", version),
    }
    for key, (method, condition) in expected.items():
        if observations[key] != {"method": method, "condition": condition, "fields": data}:
            raise AssertionError(key)
    if row != ReadRow(version):
        raise AssertionError("Input changed")
    print(json.dumps(observations, indent=2))


if __name__ == "__main__":
    main()
