#!/usr/bin/env python3
"""Run the 5-stage Parity Compute protein binder design loop."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from parity_binder_loop.config import load_config
from parity_binder_loop.pipeline import run_campaign


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Parity Compute Layer 1 binder design loop.")
    parser.add_argument("--config", type=Path, required=True, help="Path to campaign YAML config.")
    parser.add_argument("--out-dir", type=Path, required=True, help="Directory for outputs and summary.")
    parser.add_argument("--api-key", type=str, default=None, help="Optional API key (defaults to PARITY_API_KEY).")
    parser.add_argument("--base-url", type=str, default=None, help="Optional base URL (defaults to PARITY_COMPUTE_URL).")
    args = parser.parse_args()

    cfg = load_config(args.config)
    summary = run_campaign(
        cfg,
        out_dir=args.out_dir,
        api_key=args.api_key,
        base_url=args.base_url,
    )
    print(json.dumps(
        {
            "campaign": summary["campaign"],
            "total_spent_usd": summary["total_spent_usd"],
            "total_elapsed_s": summary["total_elapsed_s"],
            "ranked_count": len(summary["ranked_candidates"]),
            "csv_path": summary["csv_path"],
            "validation_errors": summary["validation_errors"],
        },
        indent=2,
    ))


if __name__ == "__main__":
    main()
