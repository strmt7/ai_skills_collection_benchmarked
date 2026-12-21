"""Check transaction serialization and preflight with the locked Azure Tables SDK."""

import json
import runpy
import unittest
from email import policy
from email.parser import BytesParser
from pathlib import Path
from unittest.mock import Mock

from azure.data.tables import TableClient

ROOT = Path(__file__).resolve().parents[2]
wire = runpy.run_path(str(ROOT / "artifacts/research/2026-12-20/table-writes/replay.py"))
example = runpy.run_path(str(Path.cwd() / "included/improved/skills/azure-table-writes/examples/quantity.py"))
set_quantity = example["set_quantity"]
set_quantities = example["set_quantities"]


def row(index, partition="sales"):
    entity = wire["ReadRow"](f'"version-{index}"')
    entity.update(PartitionKey=partition, RowKey=str(index))
    return entity


class TableWrites(unittest.TestCase):
    def test_conditional_batch_on_wire(self):
        requests = []

        def capture(request, **kwargs):
            requests.append(request)
            raise wire["Captured"]()

        transport = wire["Capture"]()
        transport.send = capture
        rows = [row(i) for i in range(100)]
        with (
            TableClient(
                "https://example.table.core.windows.net", "Inventory", credential=wire["Offline"](), transport=transport
            ) as table,
            self.assertRaises(wire["Captured"]),
        ):
            set_quantities(table, ((entity, i) for i, entity in enumerate(rows)))
        (request,) = requests
        self.assertEqual(request.method, "POST")
        header = f"Content-Type: {request.headers['Content-Type']}\r\n\r\n".encode()
        batch = BytesParser(policy=policy.default).parsebytes(header + request.body)
        (changeset,) = batch.iter_parts()
        parts = list(changeset.iter_parts())
        self.assertEqual(len(parts), len(rows))
        for i, part in enumerate(parts):
            payload = part.get_payload(decode=True)
            if not isinstance(payload, bytes):
                self.fail("Expected one binary HTTP message per operation")
            head, body = payload.split(b"\r\n\r\n", 1)
            self.assertTrue(head.startswith(b"PATCH "))
            self.assertIn(f'If-Match: "version-{i}"'.encode(), head.splitlines())
            fields = {k: v for k, v in json.loads(body).items() if not k.endswith("@odata.type")}
            self.assertEqual(fields, {"PartitionKey": "sales", "RowKey": str(i), "quantity": i})
            self.assertIs(type(fields["quantity"]), int)
            self.assertEqual(rows[i], row(i))

    def test_invalid_last_row_prevents_submission(self):
        table = Mock()
        for other in (row(0), row(1, "other"), wire["ReadRow"]("*")):
            with self.assertRaises(ValueError):
                set_quantities(table, [(row(0), 1), (other, 2)])
        with self.assertRaises(ValueError):
            set_quantities(table, [])
        table.submit_transaction.assert_not_called()

    def test_oversize_iterable_is_bounded_and_never_split(self):
        table = Mock()

        def changes():
            for i in range(101):
                yield row(i), i
            self.fail("Consumed beyond first oversized element")

        with self.assertRaisesRegex(ValueError, "100"):
            set_quantities(table, changes())
        table.submit_transaction.assert_not_called()

    def test_quantity_type_and_range(self):
        table = Mock()
        for value in (True, False, None, "1", 1.0, -(2**31) - 1, 2**31):
            with self.assertRaises(ValueError):
                set_quantity(table, row(0), value)
            with self.assertRaises(ValueError):
                set_quantities(table, [(row(0), 1), (row(1), value)])
        self.assertEqual(table.mock_calls, [])
        for value in (-(2**31), 0, 2**31 - 1):
            set_quantity(table, row(0), value)
            self.assertEqual(table.update_entity.call_args.kwargs["entity"]["quantity"], value)

    def test_failed_transaction_never_falls_back_to_individual_writes(self):
        table = Mock()
        table.submit_transaction.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            set_quantities(table, [(row(0), 1), (row(1), 2)])
        self.assertEqual(len(table.mock_calls), 1)
        table.submit_transaction.assert_called_once()
