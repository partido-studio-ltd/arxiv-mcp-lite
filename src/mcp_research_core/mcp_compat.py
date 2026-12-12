"""Run the current MCPServer API, with a local compatibility shim for SDK 1.x."""

from __future__ import annotations

from typing import Any

try:  # MCP SDK 2.x
    from mcp.server import MCPServer as MCPServer

    _SDK_V2 = True
except ImportError:  # Local and downstream users may still be on the supported 1.x line.
    from mcp.server.fastmcp import FastMCP  # type: ignore[attr-defined]

    class MCPServer(FastMCP):  # type: ignore[misc,valid-type,no-redef]
        def __init__(
            self, name: str, version: str = "0.1.0", instructions: str | None = None, **kwargs: Any
        ) -> None:
            super().__init__(name=name, instructions=instructions, **kwargs)
            self._factory_version = version

    _SDK_V2 = False


def run_server(server: Any, *, transport: str, host: str, port: int, log_level: str) -> None:
    if _SDK_V2:
        server.settings.log_level = log_level
        server.run(transport=transport, host=host, port=port)
    else:
        server.settings.host = host
        server.settings.port = port
        server.settings.log_level = log_level
        server.run(transport=transport)
