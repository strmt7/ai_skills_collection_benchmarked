"""Exercise the maintained Cosmos CLI with an isolated SDK-shaped fixture."""

from __future__ import annotations

import json
import sys
from contextlib import nullcontext
from types import ModuleType
from unittest.mock import Mock

import pytest
from helpers import ROOT

SCRIPT = ROOT / "included/improved/skills/azure-cosmos-container/scripts/setup_cosmos_container.py"
OPTIONS = ["--database", "demo", "--container", "orders", "--output", "json"]
PROPERTIES = {
    "id": "orders",
    "partitionKey": {"paths": ["/tenant", "/day"], "kind": "MultiHash"},
    "defaultTtl": 90,
    "_self": "dbs/local/colls/orders/",
    "_rid": "local-orders",
}


@pytest.fixture
def cosmos_cli(monkeypatch):
    modules = {name: ModuleType(name) for name in ("azure", "azure.core", "azure.core.exceptions", "azure.cosmos")}

    class FixtureAzureError(Exception):
        pass

    modules["azure.core.exceptions"].__dict__["AzureError"] = FixtureAzureError
    partition_key = Mock(side_effect=lambda path: {"paths": [path] if isinstance(path, str) else path})
    modules["azure.cosmos"].__dict__["PartitionKey"] = partition_key
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)

    cli = ModuleType("fixture_cosmos_cli")
    cli.__file__ = str(SCRIPT)
    exec(compile(SCRIPT.read_bytes(), str(SCRIPT), "exec"), cli.__dict__)
    client = Mock()
    client.create_database_if_not_exists.return_value.create_container_if_not_exists.return_value = (Mock(), PROPERTIES)
    container = client.get_database_client.return_value.get_container_client.return_value
    container.read.return_value = PROPERTIES
    monkeypatch.setattr(cli, "environment_client", lambda: nullcontext(client))
    return cli, client, partition_key, FixtureAzureError


def test_create_serializes_ttl_and_json_without_progress_text(cosmos_cli, capsys):
    cli, client, key, _ = cosmos_cli
    assert cli.main([*OPTIONS, "--partition-key", "tenant", "/day", "--ttl", "90", "--throughput", "400"]) == 0
    capture = capsys.readouterr()
    assert not capture.err and json.loads(capture.out)["default_ttl"] == 90
    key.assert_called_once_with(["/tenant", "/day"])
    client.create_database_if_not_exists.assert_called_once_with(id="demo")
    database = client.create_database_if_not_exists.return_value
    database.create_container_if_not_exists.assert_called_once_with(
        id="orders",
        partition_key={"paths": ["/tenant", "/day"]},
        default_ttl=90,
        indexing_policy=None,
        offer_throughput=400,
        return_properties=True,
    )


def test_info_reads_existing_configuration_without_partition_argument(cosmos_cli, capsys):
    cli, client, _, error_type = cosmos_cli
    assert cli.main([*OPTIONS, "--info"]) == 0
    capture = capsys.readouterr()
    assert not capture.err and json.loads(capture.out)["partition_kind"] == "MultiHash"
    client.create_database_if_not_exists.assert_not_called()
    database = client.get_database_client.return_value
    database.get_container_client.assert_called_once_with("orders")
    read = database.get_container_client.return_value.read
    read.side_effect = error_type("fixture container absent")
    assert cli.main([*OPTIONS, "--info"]) == 1
    capture = capsys.readouterr()
    assert not capture.out and "fixture container absent" in capture.err


@pytest.mark.parametrize(
    ("paths", "value", "message"),
    [("/other", "90", "different partition paths"), ("/tenant /day", "30", "different default TTL")],
)
def test_ensure_reports_existing_configuration_drift(cosmos_cli, capsys, paths, value, message):
    cli, _, _, _ = cosmos_cli
    assert cli.main([*OPTIONS, "--partition-key", *paths.split(), "--ttl", value]) == 1
    capture = capsys.readouterr()
    assert not capture.out and message in capture.err


@pytest.mark.parametrize(
    "creation",
    [
        ["--partition-key", "/other"],
        ["--ttl", "30"],
        ["--throughput", "400"],
        ["--serverless"],
        ["--exclude-paths", "/large/*"],
        ["--composite-index", "/tenant", "/day"],
    ],
)
def test_inspection_rejects_creation_options_before_connecting(cosmos_cli, capsys, monkeypatch, creation):
    cli, client, _, _ = cosmos_cli
    connect = Mock(return_value=nullcontext(client))
    monkeypatch.setattr(cli, "environment_client", connect)
    with pytest.raises(SystemExit) as failure:
        cli.main([*OPTIONS, "--info", *creation])
    assert failure.value.code == 2
    output = capsys.readouterr()
    assert not output.out and "--info" in output.err and creation[0] in output.err
    connect.assert_not_called()


def test_validation_precedes_client_creation(cosmos_cli, capsys):
    cli, client, _, _ = cosmos_cli
    with pytest.raises(SystemExit) as failure:
        cli.main([*OPTIONS, "--partition-key", "/tenant", "--serverless", "--throughput", "400"])
    assert failure.value.code == 2 and not client.mock_calls
    assert "--serverless" in capsys.readouterr().err


@pytest.mark.parametrize("paths", [("/first",), ("first", "/second"), ("/first/*", "/second"), ("/first/?", "/second")])
def test_invalid_composite_index_stops_before_opening_account(cosmos_cli, capsys, monkeypatch, paths):
    cli, client, _, _ = cosmos_cli
    open_client = Mock(return_value=nullcontext(client))
    monkeypatch.setattr(cli, "environment_client", open_client)

    with pytest.raises(SystemExit) as failure:
        cli.main([*OPTIONS, "--partition-key", "/tenant", "/day", "--composite-index", *paths])

    assert failure.value.code == 2
    output = capsys.readouterr()
    assert not output.out and "--composite-index requires" in output.err
    open_client.assert_not_called()
    assert not client.mock_calls
