# QuoteTrace Bench

A release-aware retrieval benchmark for a Conga CPQ support assistant. A support engineer can ask why a bundle option price changed after a parent quantity update. Two runbooks have the same title, but each describes a different release. QuoteTrace selects the matching release, ranks its runbooks and returns the source text with stable IDs.

The sample contains 12 fictional runbooks and 18 hand-labeled tickets. Release labels `v1` and `v2` belong to this fixture. It runs locally on Python 3.12 with LangGraph and LangChain Core. It needs no API key, live CPQ system, or model download.

## Try the misspelling case

From the project directory with Python 3.12 and uv 0.13.9 installed:

```bash
uv sync --locked
uv run --locked quotetrace search --release v2 -k 1 "watrfall sequncing"
uv run --locked quotetrace bench -k 3
```

The search returns `W72`, **Waterfall adjustment order**, with its release and source text. Try `"bundle option drift"` under `v1` and `v2` to see the leading result change from `Q11` to `Q12`. An unknown release returns an empty list.

## How retrieval works

LangGraph first selects the runbooks for the requested release. Two parallel LangChain retrievers then rank the eligible documents. The first uses BM25 over exact tokens. The second compares character trigrams and weights matching terms by inverse document frequency. A join combines both full rankings with reciprocal rank fusion. Each rank contributes `1 / (60 + rank)`. Ties break by runbook ID. The CLI applies the requested result limit after fusion.

The sample illustrates the retrieval stage of RAG. A search returns candidate evidence. A caller that generates answers must decide whether that evidence actually supports the question. Runbook release metadata scopes search and does not provide tenant authentication.

## Benchmark results

Measured on 8 December 2026 with the bundled dataset and a cutoff of three results.

| Ranking method | Recall@3 | MRR@3 | Correct abstentions |
| --- | ---: | ---: | ---: |
| Exact tokens (BM25) | 0.933 | 0.933 | 2/3 |
| Character trigrams | 1.000 | 1.000 | 2/3 |
| Reciprocal rank fusion | 1.000 | 1.000 | 2/3 |

Recall averages the fraction of labeled sources present in each answerable ticket's top three. Mean reciprocal rank (MRR) averages the reciprocal position of the first labeled source, assigning zero for a miss. Both use the 15 answerable tickets. Abstention counts empty result lists on the three unanswerable tickets. The JSON report includes the labels and rankings for every ticket and uses JSON null for a metric with no eligible cases.

The misspelled waterfall ticket accounts for the BM25 miss. All three methods incorrectly returned a runbook for “who can approve manual discount exceptions.” The corpus explains discount ordering but contains no approval policy. Hybrid matched the trigram baseline on this small fixture. These scores do not establish performance on real support traffic.

## Evaluate your own corpus

Copy `src/quotetrace/data/sample.json` and replace the records with runbooks and labeled tickets. Each runbook needs a unique `id`, `release`, `title` and `text`. Each ticket needs a unique `id`, `release`, `query` and an array of relevant runbook IDs. Use an empty array for an unanswerable query. The loader rejects missing references, duplicate labels and labels from a different release.

```bash
uv run --locked quotetrace --dataset my-corpus.json bench -k 3 --min-hybrid-mrr 0.90
```

The benchmark writes JSON to standard output. A failed quality threshold exits with status 1 and preserves the report. Invalid arguments or datasets exit with status 2.

## Test, audit and package

```bash
bash scripts/verify.sh
```

The script runs Ruff, pytest with a 100% application statement and branch coverage gate, Bandit on `src`, an OSV advisory audit of locked dependencies including development tools, and the sample benchmark with a 0.90 hybrid MRR threshold. It then builds a wheel and checks its metadata with Twine. Coverage, test, audit and benchmark reports go under `reports/`. The wheel goes under `dist/`. The advisory audit needs network access and fails the check if the service is unavailable.

## Azure Pipelines

Select the existing YAML file `quotetrace-bench/azure-pipelines.yml` when connecting the GitHub repository to Azure DevOps. The pipeline expects this project at `quotetrace-bench/` in the repository root. It checks relevant branch and pull-request changes and publishes the wheel and verification reports as build artifacts.

For releases, create a project-scoped Azure Artifacts feed named `daily-ai` (or edit `feedName`) and grant the pipeline's build identities the Feed Publisher role. After the checks pass, a tag matching the package version, such as `quotetrace-v0.1.0`, enables the release stage. The stage authenticates with the pipeline identity and publishes the tested wheel to that feed. [Azure Artifacts setup](https://learn.microsoft.com/en-us/azure/devops/pipelines/artifacts/pypi?view=azure-devops)

## Update behind this build

LangGraph 1.2.25 was published on 1 December 2026. Its release notes include a fix for live tool events when using the tools-only stream mode. This project pins that version and exercises its parallel graph branches and explicit join in the end-to-end tests. [Release notes](https://github.com/langchain-ai/langgraph/releases/tag/1.2.25) · [Published package](https://pypi.org/project/langgraph/1.2.25/)
