# LotLine MCP

A quality engineer gets a supplier notice for seal lot `SEAL-17`. Which finished pump batches used it, and which consumption records establish the link? LotLine answers that question against a local manufacturing ledger. A Python MCP server supplies typed evidence to a LangChain tool. LangGraph decides when a natural-language question contains enough information to call it.

## Try the sample

Use Python 3.12 and uv 0.13.13. From the `lotline-mcp/` project directory run

```bash
uv sync --locked
uv run --locked lotline 'Which finished batches used SEAL-17?'
```

| Finished batch | One shortest recorded path | Supporting event IDs |
| --- | --- | --- |
| PUMP-31 | SEAL-17 → KIT-21 → PUMP-31 | USE-01, USE-03 |
| PUMP-32 | SEAL-17 → KIT-22 → PUMP-32 | USE-02, USE-05 |

Another recorded route through KIT-22 also reaches PUMP-31. Each batch appears once. PUMP-33 used SEAL-18 and falls outside this trace. All eight lots and six consumption events in the sample are fictional.

## What happens to a question

1. The router masks lot identifiers and scores the wording against labeled examples using TF-IDF word unigrams and bigrams. It requires cosine similarity of at least 0.20 for a trace example and a lead of at least 0.05 over the best unsupported example. Explicit action verbs such as “quarantine” request an operation outside the tool's scope.
2. LangGraph returns `unsupported` for an unsupported intent, or `need_one_lot` when a trace question has zero or multiple distinct identifiers. A supported question with one lot proceeds to a LangChain tool.
3. The tool starts the installed server over stdio, calls `trace_lot`, and validates the structured MCP response. The server walks the ledger breadth first. It returns one shortest path of consumption records per reachable finished batch. Sorting by output lot and event ID makes path selection stable across input reorderings.

The classifier operates locally and requires no model service or API key. Its examples cover English downstream-trace requests. Wording outside those examples can be declined or misrouted. An MCP client with a known lot ID can call the structured tool directly.

## Connect an MCP host

Install the project in a persistent virtual environment and point a stdio-capable host at the absolute path to the installed `lotline-mcp` executable. For a host using the common `mcpServers` configuration shape, a Linux example is

```json
{
  "mcpServers": {
    "lotline": {
      "command": "/absolute/path/to/.venv/bin/lotline-mcp",
      "args": ["--ledger", "/absolute/path/to/ledger.json"]
    }
  }
}
```

Omit `args` to serve the sample. The server exposes one read-only tool, `trace_lot`, with input such as `{"lot":"SEAL-17"}`. It loads a snapshot at startup. Restart the host process to reload a changed ledger. The included CLI starts a new server for each lookup.

## Bring your own ledger

Copy `src/lotline/data/ledger.json`. Each lot has an ID and a kind (`component`, `intermediate`, or `finished`). Each directed consumption event has a unique ID, a source lot and an output lot. Lot IDs follow the bundled pattern, for example `KIT-21`. Duplicate IDs, dangling references and cycles fail validation. A finished batch can feed a later rework batch, provided the genealogy remains acyclic.

```bash
uv run --locked lotline --ledger ./my-ledger.json 'Which batches used KIT-21?'
```

| Result | Meaning |
| --- | --- |
| `traced` with batches | Each returned batch has a recorded path from the queried lot. A finished lot includes itself with an empty path. |
| `traced` with an empty list | The lot exists and the snapshot contains no path to a finished batch. |
| `unknown_lot` | The identifier is valid and absent from the snapshot. |
| `need_one_lot` | The question needs exactly one distinct lot ID. The response lists the candidates detected. |
| `unsupported` | The router declined the question. |

An omitted production event can hide an affected batch. A negative trace therefore describes the supplied records. Physical inventory, release decisions and upstream supplier identification require other evidence.

## Verify and deliver

```bash
bash scripts/verify.sh
```

The same script runs locally and in Azure Pipelines on Linux. It enforces 100% statement and branch coverage across `src/lotline`, checks Ruff, scans the source with Bandit and audits the dependency lock against OSV. It builds the wheel, validates its metadata, installs it in a fresh environment, and runs the example against the packaged MCP server. Reports are written to `reports/` and the verified wheel to `dist/`. Package installation and the advisory audit need network access.

For Azure DevOps, select `lotline-mcp/azure-pipelines.yml` from the branch containing this project. The check stage publishes test, coverage, audit and example outputs. The release stage publishes the verified wheel to a project-scoped Azure Artifacts feed named `daily-ai` when a matching version tag (for example `lotline-v0.1.0`) is built. The feed name is configurable. Grant the build identities Feed Publisher access before tagging a release. [Azure Artifacts setup](https://learn.microsoft.com/en-us/azure/devops/pipelines/artifacts/pypi?view=azure-devops)

## Platform updates used in this build

LangGraph 1.3.0 shipped on 8 December 2026. LotLine pins that release and exercises conditional routing and async tool calls on Python 3.12. [LangGraph 1.3.0](https://pypi.org/project/langgraph/1.3.0/)

The MCP Python SDK 2.3.0 release added an explicit option to disable subscriptions. LotLine uses this option because each server process hosts an immutable ledger snapshot. [MCP 2.3.0 release notes](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.3.0)
