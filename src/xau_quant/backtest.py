from __future__ import annotations

import math
from typing import Dict

import numpy as np
import pandas as pd


def max_drawdown(equity: pd.Series) -> float:
    peak = equity.cummax()
    drawdown = equity / peak - 1
    return float(drawdown.min())


def annualized_return(equity: pd.Series) -> float:
    if len(equity) < 2:
        return 0.0
    days = (equity.index[-1] - equity.index[0]).days
    if days <= 0:
        return 0.0
    return float(equity.iloc[-1] ** (365.25 / days) - 1)


def summarize_returns(returns: pd.Series, equity: pd.Series, trades: pd.Series) -> Dict[str, float]:
    daily = returns.dropna()
    ann_return = annualized_return(equity.dropna())
    ann_vol = float(daily.std() * math.sqrt(252)) if len(daily) > 2 else 0.0
    sharpe = ann_return / ann_vol if ann_vol > 0 else 0.0
    mdd = max_drawdown(equity.dropna())
    calmar = ann_return / abs(mdd) if mdd < 0 else 0.0
    wins = daily[daily != 0] > 0
    win_rate = float(wins.mean()) if len(wins) else 0.0
    return {
        "total_return": float(equity.iloc[-1] - 1),
        "annualized_return": ann_return,
        "annualized_volatility": ann_vol,
        "sharpe": float(sharpe),
        "max_drawdown": mdd,
        "calmar": float(calmar),
        "win_rate": win_rate,
        "trades": int((trades > 0).sum()),
    }


def run_backtest(signals: pd.DataFrame, config: dict) -> tuple[pd.DataFrame, Dict[str, float]]:
    frame = signals.copy()
    cost = config["strategy"]["cost_bps"] / 10000
    frame["asset_return"] = frame["close"].pct_change().fillna(0)
    frame["position_lag"] = frame["target_position"].shift(1).fillna(0)
    frame["turnover"] = frame["target_position"].diff().abs().fillna(frame["target_position"].abs())
    frame["strategy_return"] = frame["position_lag"] * frame["asset_return"] - frame["turnover"] * cost
    frame["asset_equity"] = (1 + frame["asset_return"]).cumprod()
    frame["strategy_equity"] = (1 + frame["strategy_return"]).cumprod()
    metrics = summarize_returns(frame["strategy_return"], frame["strategy_equity"], frame["turnover"])
    buy_hold = summarize_returns(frame["asset_return"], frame["asset_equity"], pd.Series(0, index=frame.index))
    metrics["buy_hold_total_return"] = buy_hold["total_return"]
    metrics["buy_hold_max_drawdown"] = buy_hold["max_drawdown"]
    return frame, metrics
