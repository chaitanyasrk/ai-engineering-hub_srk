import json
import runpy
import sys
from unittest.mock import patch

import pytest
from mcp import Client, StdioServerParameters
from mcp.types import CallToolResult
from pydantic import ValidationError

from lotline import cli, server
from lotline.ledger import load_ledger
from lotline.routing import IntentRouter
from lotline.workflow import build_workflow, read_result


@pytest.fixture(scope="module")
def router():
    return IntentRouter()


@pytest.mark.parametrize(
    ("question", "status"),
    [
        ("Which finished assemblies used seal-17?", "lookup"),
        ("Where did SEAL-17 end up?", "lookup"),
        ("Which batches used SEAL-17?", "lookup"),
        ("Show downstream genealogy for KIT-22", "lookup"),
        ("Which finished products contain SEAL-99?", "lookup"),
        ("Find affected pumps for SEAL-19", "lookup"),
        ("Trace downstream batches for SEAL-17 and SEAL-18", "need_one_lot"),
        ("List downstream batches using the suspect gasket", "need_one_lot"),
        ("Where did SEAL-17 come from?", "unsupported"),
        ("Trace from the supplier lot to finished pumps", "need_one_lot"),
        ("Which factory made SEAL-17?", "unsupported"),
        ("Quarantine all finished batches from SEAL-17", "unsupported"),
        ("Approve the invoice for SEAL-17", "unsupported"),
        ("Tell me the purchase price of SEAL-17", "unsupported"),
        ("Reset my password", "unsupported"),
    ],
)
def test_router_examples(router, question, status):
    assert router.route(question)["status"] == status


def test_id_normalization_and_boundaries(router):
    assert router.route("Which batches used seal-17 (SEAL-17)?") == {
        "status": "lookup",
        "lot": "SEAL-17",
    }
    assert router.route("Which batches used X-SEAL-17-A?") == {
        "status": "need_one_lot",
        "candidates": [],
    }


async def test_real_stdio_client_lists_contract_and_queries_tool():
    async with Client(
        StdioServerParameters(command=sys.executable, args=["-I", "-m", "lotline"])
    ) as client:
        (declaration,) = (await client.list_tools()).tools
        assert declaration.name == "trace_lot"
        assert declaration.annotations.read_only_hint is True
        assert declaration.output_schema
        ok = await client.call_tool("trace_lot", {"lot": "SEAL-18"})
        assert read_result(ok)["finished"][0]["id"] == "PUMP-33"
        unknown = await client.call_tool("trace_lot", {"lot": "SEAL-99"})
        assert read_result(unknown)["status"] == "unknown_lot"


async def test_in_process_server_contract():
    async with Client(server.create_server(load_ledger())) as session:
        result = read_result(await session.call_tool("trace_lot", {"lot": "SEAL-17"}))
    assert [b["id"] for b in result["finished"]] == ["PUMP-31", "PUMP-32"]


async def test_custom_ledger_flows_through_graph_and_child_process(tmp_path):
    path = tmp_path / "ledger with spaces.json"
    path.write_text(json.dumps({"lots": [{"id": "ITEM-42", "kind": "finished"}], "events": []}))
    result = await build_workflow(path).ainvoke({"question": "Which batches used ITEM-42?"})
    assert result["result"] == {
        "status": "traced",
        "lot": "ITEM-42",
        "finished": [{"id": "ITEM-42", "evidence": []}],
    }


async def test_unsupported_question_does_not_open_ledger(tmp_path):
    output = await build_workflow(tmp_path / "missing.json").ainvoke(
        {"question": "Reset my password"}
    )
    assert output["result"] == {"status": "unsupported"}


def test_mcp_result_errors():
    with pytest.raises(ValueError, match="rejected"):
        read_result(CallToolResult(content=[], isError=True))
    with pytest.raises(ValidationError):
        read_result(CallToolResult(content=[], structuredContent={"wrong": "shape"}))


def test_console_output(capsys):
    assert cli.main(["Which finished batches used SEAL-17?"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["finished"][1]["evidence"][-1]["id"] == "USE-05"


def test_broken_ledger_is_an_error(tmp_path, capsys):
    path = tmp_path / "invalid.json"
    path.write_text("{}")
    assert cli.main(["Which finished batches used SEAL-17?", "--ledger", str(path)]) == 1
    assert "could not complete" in capsys.readouterr().err


def test_python_module_starts_server(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["lotline"])
    with patch.object(server.MCPServer, "run", autospec=True) as launch:
        runpy.run_module("lotline", run_name="__main__")
    assert launch.call_args.kwargs == {"transport": "stdio"}
