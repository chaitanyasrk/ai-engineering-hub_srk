"""Local MCP service for a single immutable ledger snapshot."""

import argparse
from pathlib import Path

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from .ledger import Ledger, LotID, Trace, load_ledger


def create_server(ledger: Ledger) -> MCPServer:
    server = MCPServer("LotLine", subscriptions=False)

    @server.tool(
        annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False),
        structured_output=True,
    )
    def trace_lot(lot: LotID) -> Trace:
        """List finished batches reachable from one lot, with recorded consumption evidence."""
        return ledger.trace(lot)

    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Serve a read-only lot genealogy over MCP stdio")
    parser.add_argument("--ledger", type=Path)
    options = parser.parse_args(argv)
    create_server(load_ledger(options.ledger)).run(transport="stdio")
