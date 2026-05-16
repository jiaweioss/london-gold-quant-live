from __future__ import annotations

import numpy as np
import pandas as pd


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window).mean()


def rsi(series: pd.Series, window: int = 14) -> pd.Series:
    delta = series.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    avg_gain = gains.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def macd(series: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    fast = ema(series, 12)
    slow = ema(series, 26)
    line = fast - slow
    signal = ema(line, 9)
    hist = line - signal
    return line, signal, hist


def atr(frame: pd.DataFrame, window: int = 14) -> pd.Series:
    high = frame["high"]
    low = frame["low"]
    close = frame["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / window, min_periods=window, adjust=False).mean()


def add_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.copy()
    close = data["close"]
    for window in [10, 20, 50, 100, 200]:
        data[f"sma_{window}"] = sma(close, window)
    for span in [12, 20, 26, 50]:
        data[f"ema_{span}"] = ema(close, span)
    data["rsi_14"] = rsi(close, 14)
    data["macd"], data["macd_signal"], data["macd_hist"] = macd(close)
    data["atr_14"] = atr(data, 14)
    data["atr_pct"] = data["atr_14"] / close
    data["donchian_high_20"] = data["high"].rolling(20).max().shift(1)
    data["donchian_low_20"] = data["low"].rolling(20).min().shift(1)
    mid = sma(close, 20)
    std = close.rolling(20).std()
    data["bb_mid_20"] = mid
    data["bb_upper_20"] = mid + 2 * std
    data["bb_lower_20"] = mid - 2 * std
    data["momentum_63d"] = close.pct_change(63)
    data["momentum_126d"] = close.pct_change(126)
    data["momentum_252d"] = close.pct_change(252)
    return data
