#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p reports
uv sync --locked
uv run --locked ruff format --check src tests
uv run --locked ruff check src tests
uv run --locked pytest -q --junitxml=reports/tests.xml --cov-report=xml:reports/coverage.xml
uv run --locked bandit -r src -f json -o reports/bandit.json
uv audit --locked --output-format json > reports/dependencies.json
uv run --locked quotetrace bench -k 3 --min-hybrid-mrr 0.90 > reports/benchmark.json
uv build --no-build-isolation --wheel
uv run --locked twine check --strict dist/*.whl
