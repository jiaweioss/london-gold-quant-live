from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd


def _safe_float(value: Any) -> Optional[float]:
    if pd.isna(value):
        return None
    return float(value)


def _records(frame: pd.DataFrame, columns: list[str], limit: int) -> list[dict]:
    subset = frame.tail(limit)
    rows = []
    for idx, row in subset.iterrows():
        item = {"date": idx.strftime("%Y-%m-%d")}
        for col in columns:
            if col in row:
                item[col] = _safe_float(row[col])
        rows.append(item)
    return rows


def build_report(
    signals: pd.DataFrame,
    backtest: pd.DataFrame,
    metrics: Dict[str, float],
    latest_signal: Dict[str, object],
    fair_value: Optional[Dict[str, object]],
    max_pain: Optional[Dict[str, object]],
    config: dict,
    source_symbol: str,
    warnings: list[str],
) -> Dict[str, object]:
    latest = signals.iloc[-1]
    lookback = int(config["report"].get("lookback_points", 520))
    indicators = {
        "sma_20": _safe_float(latest.get("sma_20")),
        "sma_50": _safe_float(latest.get("sma_50")),
        "sma_200": _safe_float(latest.get("sma_200")),
        "rsi_14": _safe_float(latest.get("rsi_14")),
        "macd_hist": _safe_float(latest.get("macd_hist")),
        "atr_14": _safe_float(latest.get("atr_14")),
        "atr_pct": _safe_float(latest.get("atr_pct")),
        "momentum_126d": _safe_float(latest.get("momentum_126d")),
    }
    macro = {}
    for col in [
        "us_10y_yield",
        "us_10y_real_yield",
        "broad_usd_index",
        "vix",
        "brent_oil",
        "macro_score",
    ]:
        if col in latest:
            macro[col] = _safe_float(latest.get(col))

    return {
        "generated_at": pd.Timestamp.utcnow().isoformat(),
        "data_as_of": latest.name.strftime("%Y-%m-%d"),
        "source_symbol": source_symbol,
        "proxy_symbol": config["market"]["proxy_etf_symbol"],
        "latest_signal": latest_signal,
        "indicators": indicators,
        "macro": macro,
        "fair_value": fair_value,
        "max_pain": max_pain,
        "backtest": metrics,
        "series": {
            "price": _records(signals, ["close", "sma_50", "sma_200", "target_position"], lookback),
            "scores": _records(signals, ["short_score", "medium_score", "combined_score"], lookback),
            "equity": _records(backtest, ["strategy_equity", "asset_equity", "target_position"], lookback),
        },
        "warnings": warnings,
        "notes": [
            "Signals are generated from end-of-day data and executed with a one-bar lag in backtests.",
            "GLD max pain is a proxy for gold options positioning, not the official XAUUSD or CME options max pain.",
            "GitHub Pages is static; near-real-time display requires more frequent data jobs or a live API backend.",
        ],
    }


def write_report(report: Dict[str, object], output_dir: str | Path) -> Path:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    latest_path = out / "latest.json"
    with latest_path.open("w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2, allow_nan=False)
    return latest_path
