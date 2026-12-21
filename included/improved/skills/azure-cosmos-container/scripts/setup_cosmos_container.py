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
    """Open the configured Cosmos DB account client for one command.

    Yields
    ------
    CosmosClient
        Client closed when the caller leaves the context.

    Raises
    ------
    ValueError
        If the account endpoint is missing.
    ImportError
        If a required Azure SDK distribution cannot be imported.
    """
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


def _validate_composite_paths(composite: list[list[str]] | None) -> None:
    """Check that each composite index specifies absolute property paths.

    Parameters
    ----------
    composite : list[list[str]] or None
        Composite indexes in property order.

    Raises
    ------
    ValueError
        If an index has fewer than two paths or uses a nonproperty path.
    """
    for fields in composite or ():
        if len(fields) < 2:
            raise ValueError("--composite-index requires at least two property paths")
        for path in fields:
            if not path.startswith("/") or path == "/" or path.endswith(("/*", "/?")):
                raise ValueError("--composite-index requires absolute property paths without a trailing /* or /?")


def indexing_policy(exclude: list[str] | None, composite: list[list[str]] | None) -> dict[str, Any] | None:
    """Build the collection's optional Cosmos DB indexing policy.

    Parameters
    ----------
    exclude : list[str] or None
        Additional property paths to exclude from indexing.
    composite : list[list[str]] or None
        Property paths for each ascending composite index.

    Returns
    -------
    dict[str, Any] or None
        SDK policy argument, or None to use the service defaults.

    Raises
    ------
    ValueError
        If a composite index does not specify valid property paths.
    """
    _validate_composite_paths(composite)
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
    """Create missing resources and check the returned container properties.

    Parameters
    ----------
    client : CosmosClient
        Open client for the intended account.
    args : argparse.Namespace
        Parsed creation options with ordered partition paths.

    Returns
    -------
    dict[str, Any]
        Container properties from the SDK.

    Raises
    ------
    ValueError
        If the indexing input is invalid or the observed partition paths or
        requested TTL differ.
    """
    from azure.cosmos import PartitionKey

    policy = indexing_policy(args.exclude_paths, args.composite_index)
    database = client.create_database_if_not_exists(id=args.database)
    paths = args.partition_key
    key = PartitionKey(paths[0]) if len(paths) == 1 else PartitionKey(paths)
    _, observed = database.create_container_if_not_exists(
        id=args.container,
        partition_key=key,
        default_ttl=args.ttl,
        indexing_policy=policy,
        offer_throughput=args.throughput,
        return_properties=True,
    )
    if observed["partitionKey"]["paths"] != paths:
        raise ValueError(f"Container {args.container!r} has different partition paths")
    if args.ttl is not None and observed.get("defaultTtl") != args.ttl:
        raise ValueError(f"Container {args.container!r} has a different default TTL")
    return observed


def inspect(client: CosmosClient, args: argparse.Namespace) -> dict[str, Any]:
    """Read the selected container.

    Parameters
    ----------
    client : CosmosClient
        Open client for the intended account.
    args : argparse.Namespace
        Parsed database and container IDs.

    Returns
    -------
    dict[str, Any]
        Container properties returned by the SDK read.
    """
    return client.get_database_client(args.database).get_container_client(args.container).read()


def describe(args: argparse.Namespace, properties: dict[str, Any]) -> dict[str, Any]:
    """Select the observed properties shown by the command.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed database ID.
    properties : dict[str, Any]
        Container properties supplied by the SDK.

    Returns
    -------
    dict[str, Any]
        JSON-compatible database, container, partition and indexing fields.
    """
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
    """Declare the creation and inspection options.

    Returns
    -------
    argparse.ArgumentParser
        Parser for this command's account-independent arguments.
    """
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
    parser.add_argument(
        "--composite-index",
        nargs="+",
        action="append",
        metavar="PATH",
        help="Two or more absolute paths in each ascending composite index",
    )
    parser.add_argument("--info", action="store_true", help="Read existing properties without creation options")
    parser.add_argument("--output", "-o", choices=("json", "text"), default="text")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Execute one command and print the observed container properties.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments. None reads the process argument list.

    Returns
    -------
    int
        Zero after reporting the result. SDK or configuration errors return one.

    Raises
    ------
    SystemExit
        If argparse handles help or reports invalid arguments.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.info:
        for name in ("partition_key", "ttl", "throughput", "serverless", "exclude_paths", "composite_index"):
            value = getattr(args, name)
            if value is not None and value is not False:
                parser.error(f"--info cannot be combined with --{name.replace('_', '-')}")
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
    if not args.info:
        try:
            _validate_composite_paths(args.composite_index)
        except ValueError as error:
            parser.error(str(error))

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
