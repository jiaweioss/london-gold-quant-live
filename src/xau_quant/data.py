from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests
import yfinance as yf


FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"


@dataclass
class MarketBundle:
    prices: pd.DataFrame
    macro: pd.DataFrame
    proxy_prices: pd.DataFrame
    source_symbol: str
    warnings: List[str]


def _normalize_ohlc(frame: pd.DataFrame) -> pd.DataFrame:
    if isinstance(frame.columns, pd.MultiIndex):
        level0 = set(frame.columns.get_level_values(0))
        if {"Open", "High", "Low", "Close", "Adj Close", "Volume"} & level0:
            frame = frame.droplevel(1, axis=1)
        else:
            frame = frame.droplevel(0, axis=1)
    rename = {name: name.lower().replace(" ", "_") for name in frame.columns}
    frame = frame.rename(columns=rename)
    keep = [col for col in ["open", "high", "low", "close", "adj_close", "volume"] if col in frame.columns]
    frame = frame[keep].copy()
    if "close" not in frame and "adj_close" in frame:
        frame["close"] = frame["adj_close"]
    frame = frame.dropna(subset=["close"])
    frame.index = pd.to_datetime(frame.index).tz_localize(None)
    return frame.sort_index()


def download_prices(symbol: str, period: str, interval: str) -> pd.DataFrame:
    raw = yf.download(
        symbol,
        period=period,
        interval=interval,
        auto_adjust=True,
        progress=False,
        threads=False,
    )
    if raw.empty:
        raise RuntimeError(f"No price data returned for {symbol}")
    return _normalize_ohlc(raw)


def download_twelve_data(symbol: str, interval: str, api_key: str, outputsize: int = 5000) -> pd.DataFrame:
    response = requests.get(
        "https://api.twelvedata.com/time_series",
        params={
            "symbol": symbol,
            "interval": "1day" if interval == "1d" else interval,
            "outputsize": outputsize,
            "apikey": api_key,
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") == "error":
        raise RuntimeError(payload.get("message", "Twelve Data returned an error"))
    values = payload.get("values", [])
    if not values:
        raise RuntimeError("No Twelve Data values returned")
    frame = pd.DataFrame(values)
    frame["datetime"] = pd.to_datetime(frame["datetime"])
    for col in ["open", "high", "low", "close"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame["volume"] = pd.to_numeric(frame.get("volume", 0), errors="coerce").fillna(0)
    frame = frame.set_index("datetime").sort_index()
    return frame[["open", "high", "low", "close", "volume"]].dropna(subset=["close"])


def download_fred_series(series: Dict[str, str]) -> pd.DataFrame:
    frames = []
    for fred_id, alias in series.items():
        url = f"{FRED_CSV_URL}?id={fred_id}"
        data = pd.read_csv(url)
        date_col = "observation_date"
        value_col = fred_id
        data[date_col] = pd.to_datetime(data[date_col])
        data[value_col] = pd.to_numeric(data[value_col], errors="coerce")
        data = data.rename(columns={date_col: "date", value_col: alias}).set_index("date")
        frames.append(data[[alias]])
    macro = pd.concat(frames, axis=1).sort_index()
    return macro.ffill()


def download_fred_gold_price(series_id: str) -> pd.DataFrame:
    url = f"{FRED_CSV_URL}?id={series_id}"
    data = pd.read_csv(url)
    date_col = "observation_date"
    data[date_col] = pd.to_datetime(data[date_col])
    close = pd.to_numeric(data[series_id], errors="coerce").to_numpy()
    frame = pd.DataFrame(
        {
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": 0,
        },
        index=data[date_col],
    )
    frame.index.name = None
    return frame.dropna(subset=["close"]).sort_index()


def download_free_gold_api(url: str) -> pd.DataFrame:
    data = pd.read_csv(url)
    data["date"] = pd.to_datetime(data["date"], format="%Y-%m-%d", errors="coerce")
    data["price"] = pd.to_numeric(data["price"], errors="coerce")
    data = data.dropna(subset=["date", "price"]).sort_values("date")
    data = data[data["date"] >= pd.Timestamp("1975-01-01")]
    close = data["price"].to_numpy()
    frame = pd.DataFrame(
        {
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": 0,
        },
        index=data["date"],
    )
    frame.index.name = None
    return frame.dropna(subset=["close"]).sort_index()


def load_market_bundle(config: dict) -> MarketBundle:
    market = config["market"]
    warnings: List[str] = []
    source_symbol = market["primary_symbol"]

    twelve_key = os.environ.get("TWELVEDATA_API_KEY")
    if twelve_key:
        try:
            source_symbol = f"TWELVEDATA:{market.get('twelve_data_symbol', 'XAU/USD')}"
            prices = download_twelve_data(
                market.get("twelve_data_symbol", "XAU/USD"),
                market["interval"],
                twelve_key,
            )
        except Exception as exc:
            warnings.append(f"Twelve Data failed: {exc}. Falling back to Yahoo/FRED sources.")
            prices = pd.DataFrame()
    else:
        prices = pd.DataFrame()

    if prices.empty:
        source_symbol = market["primary_symbol"]
        try:
            prices = download_prices(source_symbol, market["period"], market["interval"])
        except Exception as exc:
            warnings.append(f"Primary symbol {source_symbol} failed: {exc}. Using fallback {market['fallback_symbol']}.")
            source_symbol = market["fallback_symbol"]
            try:
                prices = download_prices(source_symbol, market["period"], market["interval"])
            except Exception as fallback_exc:
                fred_gold = market.get("fred_gold_series", "GOLDAMGBD228NLBM")
                warnings.append(
                    f"Fallback symbol {source_symbol} failed: {fallback_exc}. Using FRED {fred_gold} London gold fixing."
                )
                try:
                    source_symbol = f"FRED:{fred_gold}"
                    prices = download_fred_gold_price(fred_gold)
                except Exception as fred_exc:
                    free_url = market.get("free_gold_api_url", "https://freegoldapi.com/data/latest.csv")
                    warnings.append(
                        f"FRED gold series {fred_gold} failed: {fred_exc}. Using FreeGoldAPI historical gold dataset."
                    )
                    source_symbol = "FREEGOLDAPI:GOLD"
                    prices = download_free_gold_api(free_url)

    try:
        proxy_prices = download_prices(market["proxy_etf_symbol"], market["period"], market["interval"])
    except Exception as exc:
        warnings.append(f"Proxy ETF {market['proxy_etf_symbol']} failed: {exc}. Max pain conversion may be unavailable.")
        proxy_prices = pd.DataFrame()

    try:
        macro = download_fred_series(config["fred_series"])
    except Exception as exc:
        warnings.append(f"FRED macro download failed: {exc}. Macro score will be partially unavailable.")
        macro = pd.DataFrame(index=prices.index)

    if not prices.empty:
        age_days = (pd.Timestamp.utcnow().tz_localize(None) - prices.index[-1]).days
        if age_days > 7:
            warnings.append(f"Price data is {age_days} days old; refresh source credentials or use a live market data API.")

    return MarketBundle(
        prices=prices,
        macro=macro,
        proxy_prices=proxy_prices,
        source_symbol=source_symbol,
        warnings=warnings,
    )


def merge_market_data(prices: pd.DataFrame, macro: pd.DataFrame) -> pd.DataFrame:
    data = prices.copy()
    if not macro.empty:
        data = data.join(macro, how="left")
        data[list(macro.columns)] = data[list(macro.columns)].ffill()
    return data.dropna(subset=["close"])


def compute_gld_max_pain(config: dict, spot_price: float, proxy_price: Optional[float]) -> Tuple[Optional[dict], List[str]]:
    warnings: List[str] = []
    symbol = config["market"]["proxy_etf_symbol"]
    try:
        ticker = yf.Ticker(symbol)
        expiries = list(ticker.options)
        if not expiries:
            return None, [f"No options expiries returned for {symbol}."]

        today = dt.date.today()
        parsed = [(dt.date.fromisoformat(expiry), expiry) for expiry in expiries]
        future_expiries = [item for item in parsed if item[0] >= today]
        expiry_date, expiry = future_expiries[0] if future_expiries else parsed[0]
        chain = ticker.option_chain(expiry)
        calls = chain.calls[["strike", "openInterest"]].dropna()
        puts = chain.puts[["strike", "openInterest"]].dropna()
        strikes = np.array(sorted(set(calls["strike"]).union(set(puts["strike"]))))
        if len(strikes) == 0:
            return None, [f"No strikes returned for {symbol} {expiry}."]

        call_strikes = calls["strike"].to_numpy()
        call_oi = calls["openInterest"].fillna(0).to_numpy()
        put_strikes = puts["strike"].to_numpy()
        put_oi = puts["openInterest"].fillna(0).to_numpy()
        payouts = []
        for candidate in strikes:
            call_payout = np.maximum(candidate - call_strikes, 0) * call_oi
            put_payout = np.maximum(put_strikes - candidate, 0) * put_oi
            payouts.append(float(call_payout.sum() + put_payout.sum()))
        best_idx = int(np.argmin(payouts))
        gld_max_pain = float(strikes[best_idx])

        converted = None
        if proxy_price and proxy_price > 0:
            converted = gld_max_pain * (spot_price / proxy_price)
        else:
            warnings.append("Proxy ETF price unavailable; max pain cannot be converted to XAUUSD.")

        return {
            "proxy_symbol": symbol,
            "expiry": expiry,
            "days_to_expiry": int((expiry_date - today).days),
            "proxy_max_pain": gld_max_pain,
            "spot_equivalent": converted,
            "proxy_last": proxy_price,
            "method": "GLD listed options open interest; converted by XAUUSD/GLD spot ratio.",
        }, warnings
    except Exception as exc:
        return None, [f"GLD max pain unavailable: {exc}"]
