"""CLI for recording synthetic reference traces and grading agent captures."""

import argparse
import json
import sys
from contextlib import redirect_stdout
from importlib.resources import files
from pathlib import Path

from .contracts import Capture, read_suite
from .reference import record_reference


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="paymentturn")
    parser.add_argument("--suite", type=Path, help="Custom labeled conversation suite")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("record", help="Print a reference capture to stdout")
    check = commands.add_parser("check", help="Score every turn and fail on any mismatch")
    source = check.add_mutually_exclusive_group()
    source.add_argument("--capture", type=Path, help="JSON trace from the agent under test")
    source.add_argument(
        "--regression", action="store_true", help="Score the bundled faulty capture"
    )
    args = parser.parse_args(argv)
    try:
        suite = read_suite(args.suite)
        if args.command == "record":
            print(record_reference(suite).model_dump_json(indent=2))
            return 0
        path = args.capture
        if args.regression:
            path = files("paymentturn").joinpath("data", "regression.json")
        actual = (
            record_reference(suite)
            if path is None
            else Capture.model_validate_json(path.read_bytes())
        )
        # DeepEval emits startup diagnostics. Reserve stdout for machine-readable JSON.
        with redirect_stdout(sys.stderr):
            from .scoring import evaluate

            report = evaluate(suite, actual)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    return int(bool(report["failures"]))
