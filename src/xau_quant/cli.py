from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .pipeline import run_pipeline


def parse_args() -> argparse.Namespace:
    argv = sys.argv[1:]
    if argv and argv[0] == "run":
        argv = argv[1:]
    parser = argparse.ArgumentParser(description="Generate XAUUSD quant report.")
    parser.add_argument("--config", default="config/default.json", help="Path to JSON config.")
    parser.add_argument("--period", default=None, help="Override yfinance period, e.g. 5y, 10y, max.")
    parser.add_argument("--output-dir", default=None, help="Override report output directory.")
    return parser.parse_args(argv)


def load_config(path: str) -> dict:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    if args.period:
        config["market"]["period"] = args.period
    if args.output_dir:
        config["report"]["output_dir"] = args.output_dir

    result = run_pipeline(config)
    print(f"Generated {result['latest_path']}")
    print(f"Signal: {result['action']} | score={result['score']:.1f} | price={result['price']:.2f}")
