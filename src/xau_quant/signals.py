from __future__ import annotations

import math
from typing import Dict

import numpy as np
import pandas as pd


def _bounded(value: float, low: float = -100, high: float = 100) -> float:
    if pd.isna(value):
        return 0.0
    return float(max(low, min(high, value)))


def macro_score(row: pd.Series) -> float:
    score = 0.0
    real_yield_change = row.get("us_10y_real_yield_chg_20")
    usd_return = row.get("broad_usd_index_ret_20")
    vix_change = row.get("vix_chg_20")
    oil_return = row.get("brent_oil_ret_63")

    if pd.notna(real_yield_change):
        score += -28 * math.tanh(real_yield_change / 0.28)
    if pd.notna(usd_return):
        score += -24 * math.tanh(usd_return / 0.025)
    if pd.notna(vix_change):
        score += 14 * math.tanh(vix_change / 6.0)
    if pd.notna(oil_return):
        score += 8 * math.tanh(oil_return / 0.12)
    return _bounded(score, -45, 45)


def add_macro_features(data: pd.DataFrame) -> pd.DataFrame:
    frame = data.copy()
    for col in ["us_10y_real_yield", "us_10y_yield", "vix"]:
        if col in frame:
            frame[f"{col}_chg_20"] = frame[col].diff(20)
    for col in ["broad_usd_index", "brent_oil"]:
        if col in frame:
            frame[f"{col}_ret_20"] = frame[col].pct_change(20)
            frame[f"{col}_ret_63"] = frame[col].pct_change(63)
    frame["macro_score"] = frame.apply(macro_score, axis=1)
    return frame


def score_short(row: pd.Series) -> float:
    close = row["close"]
    score = 0.0

    if close > row.get("ema_20", np.nan) > row.get("ema_50", np.nan):
        score += 26
    elif close < row.get("ema_20", np.nan) < row.get("ema_50", np.nan):
        score -= 26

    macd_hist = row.get("macd_hist")
    if pd.notna(macd_hist):
        score += 18 * math.tanh(macd_hist / max(close * 0.0015, 1e-6))

    rsi = row.get("rsi_14")
    if pd.notna(rsi):
        if 45 <= rsi <= 68:
            score += 14
        elif rsi >= 75:
            score -= 14
        elif rsi <= 30:
            score += 9
        elif rsi < 42:
            score -= 8

    if pd.notna(row.get("donchian_high_20")) and close > row["donchian_high_20"]:
        score += 20
    if pd.notna(row.get("donchian_low_20")) and close < row["donchian_low_20"]:
        score -= 20

    if pd.notna(row.get("bb_upper_20")) and close > row["bb_upper_20"] and rsi and rsi > 72:
        score -= 8
    if pd.notna(row.get("bb_lower_20")) and close < row["bb_lower_20"] and rsi and rsi < 32:
        score += 8

    return _bounded(score)


def score_medium(row: pd.Series) -> float:
    close = row["close"]
    score = 0.0
    if close > row.get("sma_200", np.nan):
        score += 18
    elif close < row.get("sma_200", np.nan):
        score -= 18

    if row.get("sma_50", np.nan) > row.get("sma_200", np.nan):
        score += 22
    elif row.get("sma_50", np.nan) < row.get("sma_200", np.nan):
        score -= 22

    mom = row.get("momentum_126d")
    if pd.notna(mom):
        score += 24 * math.tanh(mom / 0.12)

    mom_252 = row.get("momentum_252d")
    if pd.notna(mom_252):
        score += 10 * math.tanh(mom_252 / 0.18)

    score += row.get("macro_score", 0.0)
    return _bounded(score)


def target_position(score: float, config: dict) -> float:
    strategy = config["strategy"]
    if score >= strategy["buy_threshold"]:
        return 1.0
    if score >= strategy["trim_threshold"]:
        return 0.5
    if score <= strategy["strong_sell_threshold"] and strategy.get("allow_short", False):
        return -0.5
    if score <= strategy["sell_threshold"]:
        return 0.0
    return 0.0


def action_from_positions(current: float, previous: float, score: float, config: dict) -> str:
    if current > previous + 0.1:
        return "BUY"
    if current < previous - 0.1:
        return "SELL" if current <= 0 else "REDUCE"
    if current >= 0.9:
        return "HOLD_LONG"
    if current >= 0.4:
        return "HOLD_HALF"
    if score <= config["strategy"]["sell_threshold"]:
        return "AVOID"
    return "WAIT"


def confidence_from_score(score: float) -> str:
    strength = abs(score)
    if strength >= 55:
        return "high"
    if strength >= 32:
        return "medium"
    return "low"


def build_signals(data: pd.DataFrame, config: dict) -> pd.DataFrame:
    frame = add_macro_features(data)
    frame["short_score"] = frame.apply(score_short, axis=1)
    frame["medium_score"] = frame.apply(score_medium, axis=1)
    weights = config["strategy"]
    frame["combined_score"] = (
        weights["short_weight"] * frame["short_score"]
        + weights["medium_weight"] * frame["medium_score"]
    )
    vol_cut = frame["atr_pct"] > frame["atr_pct"].rolling(252, min_periods=60).quantile(0.9)
    frame.loc[vol_cut.fillna(False), "combined_score"] *= 0.75
    frame["target_position"] = frame["combined_score"].apply(lambda value: target_position(value, config))
    frame["action"] = [
        action_from_positions(cur, prev, score, config)
        for cur, prev, score in zip(
            frame["target_position"],
            frame["target_position"].shift(1).fillna(0),
            frame["combined_score"],
        )
    ]
    return frame


def latest_signal_payload(signals: pd.DataFrame, config: dict) -> Dict[str, object]:
    latest = signals.dropna(subset=["combined_score"]).iloc[-1]
    previous = signals.dropna(subset=["combined_score"]).iloc[-2]
    atr = latest.get("atr_14", np.nan)
    close = latest["close"]
    stop = None
    take_profit = None
    if pd.notna(atr):
        stop = close - config["strategy"]["atr_stop_multiple"] * atr
        take_profit = close + config["strategy"]["atr_take_profit_multiple"] * atr
    return {
        "date": latest.name.strftime("%Y-%m-%d"),
        "price": float(close),
        "action": latest["action"],
        "confidence": confidence_from_score(float(latest["combined_score"])),
        "target_position": float(latest["target_position"]),
        "previous_position": float(previous["target_position"]),
        "combined_score": float(latest["combined_score"]),
        "short_score": float(latest["short_score"]),
        "medium_score": float(latest["medium_score"]),
        "stop_loss": None if stop is None else float(stop),
        "take_profit": None if take_profit is None else float(take_profit),
    }
