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
    personal = build_personal_advice(config, latest_signal)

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
        "personal_advice": personal,
        "backtest": metrics,
        "series": {
            "price": _records(signals, ["close", "sma_50", "sma_200", "target_position"], lookback),
            "scores": _records(signals, ["short_score", "medium_score", "combined_score"], lookback),
            "equity": _records(backtest, ["strategy_equity", "asset_equity", "target_position"], lookback),
        },
        "warnings": warnings,
        "notes": [
            "信号基于收盘后数据生成，回测默认按下一根K线执行。",
            "GLD 最大痛点只是黄金期权情绪代理，不等同于伦敦金或 COMEX 官方最大痛点。",
            "GitHub Pages 是静态页面，强实时行情需要额外接入后端或行情 WebSocket。",
        ],
    }


def build_personal_advice(config: dict, latest_signal: Dict[str, object]) -> Optional[Dict[str, object]]:
    personal = config.get("personal")
    if not personal:
        return None
    portfolio = float(personal.get("portfolio_value_cny", 0))
    current_pct = float(personal.get("current_position_pct", 0))
    target_pct = float(latest_signal.get("target_position", 0))
    max_pct = float(personal.get("max_single_asset_pct", 1))
    current_exposure = portfolio * current_pct
    target_exposure = portfolio * target_pct
    adjustment = target_exposure - current_exposure
    if adjustment < -1:
        adjustment_text = f"降低约 ¥{abs(adjustment):,.0f} 敞口"
    elif adjustment > 1:
        adjustment_text = f"增加约 ¥{adjustment:,.0f} 敞口"
    else:
        adjustment_text = "无需明显调整"
    risk_level = "偏高" if current_pct > max_pct else "可控"
    if current_pct >= 0.95:
        risk_level = "满仓，风险偏高"
    return {
        "portfolio_value_cny": portfolio,
        "current_position_pct": current_pct,
        "target_position_pct": target_pct,
        "max_single_asset_pct": max_pct,
        "current_exposure_cny": current_exposure,
        "target_exposure_cny": target_exposure,
        "adjustment_cny": adjustment,
        "adjustment_text": adjustment_text,
        "risk_level": risk_level,
        "note": personal.get("notes"),
    }


def write_report(report: Dict[str, object], output_dir: str | Path) -> Path:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    latest_path = out / "latest.json"
    with latest_path.open("w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2, allow_nan=False)
    return latest_path
