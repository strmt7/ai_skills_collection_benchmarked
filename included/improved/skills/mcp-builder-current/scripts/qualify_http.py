"""Verify Python MCP Streamable HTTP through a temporary loopback endpoint."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import platform
import socket
from importlib.metadata import version
from typing import Any


async def qualify() -> dict[str, Any]:
    """Start a local HTTP server and verify its tool and session behavior.

    Returns
    -------
    dict
        Runtime and protocol versions, tool results and cleanup checks.

    Raises
    ------
    ImportError
        If the Python SDK or its HTTP dependencies are unavailable.
    OSError
        If the local socket cannot be opened.
    TimeoutError
        If startup, a request or shutdown exceeds its time limit.
    RuntimeError
        If a protocol or lifecycle assertion fails.
    """
    import httpx2
    import uvicorn
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    from mcp.server import MCPServer

    responses: list[tuple[str, int, bool]] = []
    server = MCPServer("loopback-sdk-control")

    @server.tool()
    def add(left: int, right: int) -> int:
        """Add two sample integers."""
        return left + right

    async def observe(response: httpx2.Response) -> None:
        responses.append(
            (
                response.request.method,
                response.status_code,
                bool(response.headers.get("mcp-session-id")),
            )
        )

    host = "127.0.0.1"
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((host, 0))
        listener.listen(16)
        port = listener.getsockname()[1]
        app = server.streamable_http_app(json_response=True, stateless_http=False, host=host)
        service = uvicorn.Server(
            uvicorn.Config(
                app,
                host=host,
                port=port,
                log_level="critical",
                access_log=False,
                timeout_keep_alive=2,
                timeout_graceful_shutdown=3,
            )
        )
        running = asyncio.create_task(service.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(18):
                while not service.started:
                    if running.done():
                        await running
                        raise RuntimeError("The fixture HTTP server exited before starting")
                    await asyncio.sleep(0.025)
                async with (
                    httpx2.AsyncClient(trust_env=False, timeout=5, event_hooks={"response": [observe]}) as request,
                    streamable_http_client(f"http://{host}:{port}/mcp", http_client=request) as (read, write),
                    ClientSession(read, write) as session,
                ):
                    handshake = await session.initialize()
                    tools = await session.list_tools()
                    if [item.name for item in tools.tools] != ["add"]:
                        raise RuntimeError("Tool discovery did not return the fixture tool")
                    positive = await session.call_tool("add", {"left": 3, "right": 4}, read_timeout_seconds=4)
                    negative = await session.call_tool("add", {"left": "invalid", "right": 4}, read_timeout_seconds=4)
                    result = positive.model_dump(by_alias=True)
                    rejection = negative.model_dump(by_alias=True)
                    if result["isError"] or result["structuredContent"] != {"result": 7}:
                        raise RuntimeError("The tool did not return the expected structured result")
                    if not rejection["isError"]:
                        raise RuntimeError("The tool accepted an invalid argument")
                session_observed = any(
                    method == "POST" and status == 200 and has_session for method, status, has_session in responses
                )
                terminated = any(method == "DELETE" and status in {200, 204} for method, status, _ in responses)
                if not session_observed or not terminated:
                    raise RuntimeError("The HTTP session did not initialize and terminate as expected")
        finally:
            service.should_exit = True
            await asyncio.wait_for(running, timeout=6)
    if listener.fileno() != -1 or not running.done():
        raise RuntimeError("The fixture server did not release its resources")
    return {
        "python": platform.python_version(),
        "mcp_sdk": version("mcp"),
        "transport": "loopback Streamable HTTP",
        "protocol": handshake.model_dump(by_alias=True)["protocolVersion"],
        "listed_tools": len(tools.tools),
        "structured_sum": result["structuredContent"]["result"],
        "invalid_arguments_rejected": True,
        "session_header_observed": session_observed,
        "session_delete_succeeded": terminated,
        "owned_socket_closed": True,
    }


def main(argv: list[str] | None = None) -> int:
    """Run the loopback fixture and print its JSON result.

    Parameters
    ----------
    argv : list of str or None, optional
        Command arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero for a completed verification, or one for a reported failure.
    """
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    logging.basicConfig(level=logging.CRITICAL)
    try:
        result = asyncio.run(qualify())
    except (ImportError, OSError, RuntimeError) as error:
        print(json.dumps({"ok": False, "error": str(error)}))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
