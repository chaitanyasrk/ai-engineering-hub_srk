"""Run a local question against an installed LotLine MCP server."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import MCPError

from .workflow import build_workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lotline")
    parser.add_argument("question")
    parser.add_argument("--ledger", type=Path, help="Local JSON ledger for the MCP process")
    args = parser.parse_args(argv)
    try:
        state = asyncio.run(build_workflow(args.ledger).ainvoke({"question": args.question}))
    except (MCPError, OSError, ExceptionGroup, ValueError, TimeoutError) as exc:
        print(f"LotLine could not complete the lookup: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(state["result"], indent=2))
    return 0
