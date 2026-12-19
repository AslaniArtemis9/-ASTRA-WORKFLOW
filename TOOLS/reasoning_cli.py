#!/usr/bin/env python3
"""Command-line interface for the ASTRA Reasoning Engine."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

try:
    from TOOLS.reasoning_engine import analyze_case, load_json, render_markdown, validate_case, write_json
except ModuleNotFoundError:
    from reasoning_engine import analyze_case, load_json, render_markdown, validate_case, write_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ASTRA structured reasoning and decision-support tools")
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser("validate", help="validate a decision case JSON file")
    validate.add_argument("--input", required=True)
    analyze = sub.add_parser("analyze", help="rank alternatives and run sensitivity analysis")
    analyze.add_argument("--input", required=True)
    analyze.add_argument("--output", help="Markdown report path")
    analyze.add_argument("--json-output", help="machine-readable JSON result path")
    analyze.add_argument("--tie-tolerance", type=float, default=0.05)
    args = parser.parse_args(argv)
    try:
        case = load_json(args.input)
        errors = validate_case(case)
        if args.command == "validate":
            if errors:
                print("Invalid decision case:", file=sys.stderr)
                print("\n".join(f"- {error}" for error in errors), file=sys.stderr)
                return 1
            print("Valid decision case.")
            return 0
        result = analyze_case(case, tie_tolerance=args.tie_tolerance)
        report = render_markdown(result)
        if args.output:
            Path(args.output).parent.mkdir(parents=True, exist_ok=True)
            Path(args.output).write_text(report, encoding="utf-8")
            print(f"Markdown report written: {args.output}")
        else:
            print(report)
        if args.json_output:
            write_json(args.json_output, result)
            print(f"JSON result written: {args.json_output}")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
