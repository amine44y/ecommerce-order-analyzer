"""Command-line interface for the E-commerce Order Analyzer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import analyze_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ecommerce-order-analyzer",
        description=(
            "Clean and analyze e-commerce / cash-on-delivery orders from CSV. "
            "English, French, and Arabic headers and statuses are supported."
        ),
        epilog=(
            "Example: ecommerce-order-analyzer examples/orders_messy.csv "
            "--output-dir examples/output"
        ),
    )
    parser.add_argument("input", type=Path, help="Path to the orders CSV file")
    parser.add_argument(
        "-o", "--output-dir", type=Path, default=Path("output"),
        help="Directory for generated reports (default: output)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    args = build_parser().parse_args(argv)
    try:
        summary = analyze_file(args.input, args.output_dir)
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nReports written to: {args.output_dir}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
