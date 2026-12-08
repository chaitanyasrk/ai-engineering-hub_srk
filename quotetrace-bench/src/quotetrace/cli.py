"""Command line interface for individual searches and regression evaluations."""

import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from .dataset import load_dataset
from .evaluation import evaluate
from .workflow import build_search


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quotetrace")
    parser.add_argument("--dataset", type=Path, help="Use a local labeled JSON dataset")
    commands = parser.add_subparsers(dest="command", required=True)
    search = commands.add_parser("search", help="Return ranked matching runbooks")
    search.add_argument("--release", required=True)
    search.add_argument("query")
    bench = commands.add_parser("bench", help="Compare retrieval strategies")
    bench.add_argument("--min-hybrid-mrr", type=float)
    for command in (search, bench):
        command.add_argument("-k", type=int, default=3)
    args = parser.parse_args(argv)
    if args.k < 1:
        parser.error("k must be positive")
    try:
        dataset = load_dataset(args.dataset)
    except (OSError, ValidationError) as exc:
        parser.error(str(exc))
    if args.command == "search":
        graph = build_search(dataset.runbooks)
        state = graph.invoke({"query": args.query, "release": args.release})
        index = {doc.id: doc for doc in dataset.runbooks}
        result = [index[key].model_dump() for key in state["hybrid"][: args.k]]
    else:
        threshold = args.min_hybrid_mrr
        if threshold is not None and not 0 <= threshold <= 1:
            parser.error("min-hybrid-mrr must be between 0 and 1")
        result = evaluate(dataset, args.k)
        score = result["metrics"]["hybrid"]["mrr_at_k"]
        if threshold is not None and (score is None or score < threshold):
            print(json.dumps(result, indent=2))
            return 1
    print(json.dumps(result, indent=2))
    return 0
