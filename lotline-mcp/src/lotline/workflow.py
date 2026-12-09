"""Route a support question and invoke the typed LangChain tool over MCP."""

import asyncio
import sys
from pathlib import Path
from typing import TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from mcp import Client, StdioServerParameters
from mcp.types import CallToolResult

from .ledger import Trace
from .routing import IntentRouter


class Question(TypedDict):
    question: str
    result: dict


def read_result(response: CallToolResult) -> dict:
    if response.is_error:
        raise ValueError("MCP trace tool rejected the request")
    return Trace.model_validate(response.structured_content).model_dump(mode="json")


def build_workflow(ledger_path: Path | None = None):
    router = IntentRouter()
    arguments = ["-I", "-m", "lotline"]
    if ledger_path is not None:
        arguments.extend(["--ledger", str(ledger_path.resolve())])
    parameters = StdioServerParameters(command=sys.executable, args=arguments)

    @tool
    async def trace_lot(lot: str) -> dict:
        """Retrieve evidence for a lot using a locally launched MCP server."""
        async with asyncio.timeout(20):
            async with Client(parameters) as client:
                response = await client.call_tool("trace_lot", {"lot": lot})
                return read_result(response)

    def route(state: Question):
        return {"result": router.route(state["question"])}

    async def lookup(state: Question):
        return {"result": await trace_lot.ainvoke({"lot": state["result"]["lot"]})}

    def next_step(state: Question):
        return "lookup" if state["result"]["status"] == "lookup" else END

    graph = StateGraph(Question)
    graph.add_node("route", route)
    graph.add_node("lookup", lookup)
    graph.add_edge(START, "route")
    graph.add_conditional_edges("route", next_step, ["lookup", END])
    graph.add_edge("lookup", END)
    return graph.compile()
