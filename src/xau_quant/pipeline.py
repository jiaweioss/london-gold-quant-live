from __future__ import annotations

from typing import Dict

from .backtest import run_backtest
from .data import compute_gld_max_pain, load_market_bundle, merge_market_data
from .indicators import add_indicators
from .report import build_report, write_report
from .signals import build_signals, latest_signal_payload
from .value import estimate_fair_value


def run_pipeline(config: dict) -> Dict[str, object]:
    bundle = load_market_bundle(config)
    market = merge_market_data(bundle.prices, bundle.macro)
    indicator_data = add_indicators(market)
    signals = build_signals(indicator_data, config).dropna(subset=["sma_200"]).copy()
    backtest, metrics = run_backtest(signals, config)
    latest_signal = latest_signal_payload(signals, config)
    fair_value = estimate_fair_value(signals, config["strategy"].get("fair_value_window", 756))

    proxy_last = None
    if not bundle.proxy_prices.empty:
        proxy_last = float(bundle.proxy_prices["close"].dropna().iloc[-1])
    max_pain, max_pain_warnings = compute_gld_max_pain(
        config,
        spot_price=float(signals["close"].iloc[-1]),
        proxy_price=proxy_last,
    )
    warnings = bundle.warnings + max_pain_warnings

    report = build_report(
        signals=signals,
        backtest=backtest,
        metrics=metrics,
        latest_signal=latest_signal,
        fair_value=fair_value,
        max_pain=max_pain,
        config=config,
        source_symbol=bundle.source_symbol,
        warnings=warnings,
    )
    latest_path = write_report(report, config["report"]["output_dir"])
    return {
        "latest_path": str(latest_path),
        "action": latest_signal["action"],
        "score": latest_signal["combined_score"],
        "price": latest_signal["price"],
    }
