#!/usr/bin/env python3
"""Validate a ranked candidate CSV against the campaign submission contract."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from parity_binder_loop.submission import validate_submission_csv


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a Parity binder submission CSV.")
    parser.add_argument("csv_path", type=Path, help="Path to ranked_candidates.csv.")
    parser.add_argument("--max-rows", type=int, default=20)
    parser.add_argument("--min-length", type=int, default=10)
    parser.add_argument("--max-length", type=int, default=250)
    args = parser.parse_args()

    errors = validate_submission_csv(
        args.csv_path,
        max_rows=args.max_rows,
        min_length=args.min_length,
        max_length=args.max_length,
    )
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        sys.exit(1)
    print(f"OK: {args.csv_path} passed all submission checks.")


if __name__ == "__main__":
    main()
