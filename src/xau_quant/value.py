from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd


def estimate_fair_value(data: pd.DataFrame, window: int = 756) -> Optional[Dict[str, object]]:
    feature_cols = [
        "us_10y_real_yield",
        "broad_usd_index",
        "vix",
        "brent_oil",
    ]
    available = [col for col in feature_cols if col in data.columns]
    if len(available) < 2:
        return None

    frame = data[["close"] + available].dropna().copy()
    if len(frame) < max(260, len(available) + 30):
        return None

    if "broad_usd_index" in frame:
        frame["broad_usd_index"] = np.log(frame["broad_usd_index"])
    if "vix" in frame:
        frame["vix"] = np.log(frame["vix"])
    if "brent_oil" in frame:
        frame["brent_oil"] = np.log(frame["brent_oil"])

    sample = frame.tail(window) if len(frame) > window else frame
    y = np.log(sample["close"].to_numpy())
    x = sample[available].to_numpy(dtype=float)
    x = np.column_stack([np.ones(len(x)), x])
    beta, *_ = np.linalg.lstsq(x, y, rcond=None)
    fitted = x @ beta
    residual = y - fitted
    latest_features = np.array([1.0] + [frame.iloc[-1][col] for col in available], dtype=float)
    log_fair_value = float(latest_features @ beta)
    fair_value = float(np.exp(log_fair_value))
    spot = float(frame.iloc[-1]["close"])
    gap_pct = spot / fair_value - 1
    r2 = 1 - float(np.sum(residual**2) / np.sum((y - y.mean()) ** 2))
    return {
        "fair_value": fair_value,
        "spot": spot,
        "gap_pct": float(gap_pct),
        "r2": r2,
        "window_days": int(len(sample)),
        "features": available,
        "method": "Rolling log-price OLS using real yield, USD index, VIX and oil where available.",
    }
