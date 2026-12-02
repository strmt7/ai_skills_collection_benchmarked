"""Create a missing Cosmos DB NoSQL container or inspect its current properties."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from azure.core.credentials import TokenCredential
    from azure.cosmos import CosmosClient


@contextmanager
def environment_client() -> Iterator[CosmosClient]:
    from azure.cosmos import CosmosClient

    endpoint = os.environ.get("COSMOS_ENDPOINT")
    if not endpoint:
        raise ValueError("Set COSMOS_ENDPOINT to the intended account URL")
    with ExitStack() as stack:
        credential: str | TokenCredential | None = os.environ.get("COSMOS_KEY")
        if not credential:
            from azure.identity import DefaultAzureCredential

            credential = stack.enter_context(DefaultAzureCredential())
        yield stack.enter_context(CosmosClient(endpoint, credential=credential))


def indexing_policy(exclude: list[str] | None, composite: list[list[str]] | None) -> dict[str, Any] | None:
    if not exclude and not composite:
        return None
    excluded = dict.fromkeys([*(exclude or []), "/_etag/?"])
    policy: dict[str, Any] = {
        "indexingMode": "consistent",
        "automatic": True,
        "includedPaths": [{"path": "/*"}],
        "excludedPaths": [{"path": path} for path in excluded],
    }
    if composite:
        policy["compositeIndexes"] = [[{"path": path, "order": "ascending"} for path in index] for index in composite]
    return policy


def ensure(client: CosmosClient, args: argparse.Namespace) -> dict[str, Any]:
    from azure.cosmos import PartitionKey

    database = client.create_database_if_not_exists(id=args.database)
    paths = args.partition_key
    key = PartitionKey(paths[0]) if len(paths) == 1 else PartitionKey(paths)
    _, observed = database.create_container_if_not_exists(
        id=args.container,
        partition_key=key,
        default_ttl=args.ttl,
        indexing_policy=indexing_policy(args.exclude_paths, args.composite_index),
        offer_throughput=args.throughput,
        return_properties=True,
    )
    if observed["partitionKey"]["paths"] != paths:
        raise ValueError(f"Container {args.container!r} has different partition paths")
    if args.ttl is not None and observed.get("defaultTtl") != args.ttl:
        raise ValueError(f"Container {args.container!r} has a different default TTL")
    return observed


def inspect(client: CosmosClient, args: argparse.Namespace) -> dict[str, Any]:
    return client.get_database_client(args.database).get_container_client(args.container).read()


def describe(args: argparse.Namespace, properties: dict[str, Any]) -> dict[str, Any]:
    partition = properties["partitionKey"]
    return {
        "database": args.database,
        "container": properties["id"],
        "partition_key": partition["paths"],
        "partition_kind": partition["kind"],
        "default_ttl": properties.get("defaultTtl"),
        "indexing_policy": properties.get("indexingPolicy"),
        "self_link": properties.get("_self"),
        "resource_id": properties.get("_rid"),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", "-d", required=True, help="Database ID")
    parser.add_argument("--container", "-c", required=True, help="Container ID")
    parser.add_argument("--partition-key", "-pk", nargs="+", help="Partition paths for creation")
    capacity = parser.add_mutually_exclusive_group()
    capacity.add_argument("--throughput", "-t", type=int, help="Request dedicated RU/s when creating the container")
    capacity.add_argument(
        "--serverless", action="store_true", help="Omit dedicated throughput for a serverless account"
    )
    parser.add_argument("--ttl", type=int, help="Default TTL in seconds or -1 for per-item TTL")
    parser.add_argument("--exclude-paths", nargs="+", help="Non-indexed paths for creation")
    parser.add_argument("--composite-index", nargs="+", action="append", metavar="PATH", help="Ascending indexed paths")
    parser.add_argument("--info", action="store_true", help="Read the existing container properties")
    parser.add_argument("--output", "-o", choices=("json", "text"), default="text")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.info and not args.partition_key:
        parser.error("--partition-key is required when creating a container")
    if args.partition_key:
        args.partition_key = ["/" + path.lstrip("/") for path in args.partition_key]
        if "/" in args.partition_key or len(set(args.partition_key)) != len(args.partition_key):
            parser.error("--partition-key requires distinct nonempty paths")
    if args.throughput is not None and args.throughput <= 0:
        parser.error("--throughput must be positive")
    if args.ttl is not None and (args.ttl < -1 or args.ttl == 0):
        parser.error("--ttl must be positive or -1")

    try:
        from azure.core.exceptions import AzureError
    except ImportError as error:
        print(f"Unable to load azure-cosmos ({error})", file=sys.stderr)
        return 1
    try:
        with environment_client() as client:
            observed = inspect(client, args) if args.info else ensure(client, args)
            result = describe(args, observed)
    except (AzureError, ImportError, ValueError) as error:
        print(f"Cosmos DB request failed ({error})", file=sys.stderr)
        return 1

    if args.output == "json":
        print(json.dumps(result, indent=2))
    else:
        for field, value in result.items():
            print(f"{field.replace('_', ' ').capitalize()} {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
