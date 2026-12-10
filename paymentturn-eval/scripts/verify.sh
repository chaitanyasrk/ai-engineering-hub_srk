#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project_dir=$PWD
mkdir -p reports
uv sync --locked
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked pytest -q --junitxml=reports/tests.xml --cov-report=xml:reports/coverage.xml
uv run --locked bandit -r src -f json -o reports/bandit.json
uv audit --locked --output-format json > reports/dependencies.json

smoke_dir=$(mktemp -d)
trap 'rm -rf "$smoke_dir"' EXIT
uv build --no-build-isolation --wheel --out-dir "$smoke_dir/dist"
uv run --locked twine check --strict "$smoke_dir"/dist/*.whl
uv export --locked --no-dev --no-emit-project --format requirements.txt -o "$smoke_dir/runtime.txt" >/dev/null
uv venv "$smoke_dir/venv" --python "$(uv run --locked python -c 'import sys; print(sys.executable)')"
uv pip install --python "$smoke_dir/venv/bin/python" --require-hashes -r "$smoke_dir/runtime.txt"
uv pip install --python "$smoke_dir/venv/bin/python" --no-deps "$smoke_dir"/dist/*.whl
cd "$smoke_dir"
cli="$smoke_dir/venv/bin/paymentturn"
"$cli" record > reference.json
"$cli" check --capture reference.json > "$project_dir/reports/reference.json"
regression_exit=0
"$cli" check --regression > "$project_dir/reports/regression.json" || regression_exit=$?
test "$regression_exit" = 1
"$smoke_dir/venv/bin/python" - "$project_dir/reports" <<'PY'
import json
import sys
from pathlib import Path

reports = Path(sys.argv[1])
good = json.loads((reports / "reference.json").read_bytes())
bad = json.loads((reports / "regression.json").read_bytes())
if good["turns_passed"] != 20 or good["failures"]:
    raise SystemExit("Installed wheel failed the reference trace")
if bad["turns_passed"] != 16 or bad["final_replies_passed"] != 10 or len(bad["failures"]) != 4:
    raise SystemExit("Installed wheel missed the seeded regressions")
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
