"""Klines fetcher for v6 backtest.

Fetches OHLCV from Gate.io USDT-perp for D1, 4h, 1h timeframes.
Caches outside the code package for fast reload.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import ccxt
import pandas as pd

_TRADING_DIR = Path(__file__).resolve().parents[2]
_LOCAL_DATA_ROOT = _TRADING_DIR / "materialy" / "dane_rynkowe" / "v6_zones"
_DEFAULT_DATA_ROOT = _LOCAL_DATA_ROOT if (_TRADING_DIR / "materialy").exists() else Path(__file__).parent / "data"
DATA_DIR = Path(os.getenv("V6_MARKET_DATA_DIR", str(_DEFAULT_DATA_ROOT))) / "klines"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Gate.io API limit per request
LIMIT = 1000

TIMEFRAMES = {
    "1d": 86400 * 1000,
    "4h": 14400 * 1000,
    "1h": 3600 * 1000,
    "15m": 900 * 1000,
}


def _gate() -> ccxt.gateio:
    return ccxt.gateio({
        "options": {"defaultType": "swap"},
        "enableRateLimit": True,
    })


def _cache_path(symbol: str, tf: str) -> Path:
    return DATA_DIR / f"{symbol}_{tf}.parquet"


def fetch_klines(symbol: str, tf: str, days: int) -> pd.DataFrame:
    """Fetch klines for symbol/tf for last N days. Cache to parquet.

    Returns DataFrame with columns: ts, open, high, low, close, volume.
    Index: ts (UTC datetime).
    """
    pair = f"{symbol}/USDT:USDT"
    cache = _cache_path(symbol, tf)

    end_ms = int(time.time() * 1000)
    start_ms = end_ms - days * 86400 * 1000
    tf_ms = TIMEFRAMES[tf]

    ex = _gate()
    all_bars: list[list] = []
    cursor = start_ms

    print(f"[{symbol}/{tf}] fetching {days}d...")
    while cursor < end_ms:
        try:
            batch = ex.fetch_ohlcv(pair, timeframe=tf, since=cursor, limit=LIMIT)
        except Exception as e:
            print(f"  ERROR: {e}, retry in 3s...")
            time.sleep(3)
            continue
        if not batch:
            break
        all_bars.extend(batch)
        cursor = batch[-1][0] + tf_ms
        time.sleep(0.25)  # rate limit polite

    if not all_bars:
        raise RuntimeError(f"No bars fetched for {symbol}/{tf}")

    df = pd.DataFrame(all_bars, columns=["ts", "open", "high", "low", "close", "volume"])
    df["ts"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    df = df.drop_duplicates(subset="ts").sort_values("ts").reset_index(drop=True)

    df.to_parquet(cache, compression="snappy")
    print(f"  saved {len(df)} bars -> {cache.name}")
    return df


def load_klines(symbol: str, tf: str) -> pd.DataFrame:
    """Load cached klines if exists, else raise."""
    cache = _cache_path(symbol, tf)
    if not cache.exists():
        raise FileNotFoundError(f"No cache for {symbol}/{tf}. Run fetch_klines first.")
    return pd.read_parquet(cache)


def fetch_all_symbols(symbols: list[str], days_per_tf: dict[str, int]) -> None:
    """Fetch klines for all symbols across multiple timeframes.

    Example: days_per_tf = {"1d": 365, "4h": 180, "1h": 90, "15m": 30}
    """
    total = len(symbols) * len(days_per_tf)
    done = 0
    for sym in symbols:
        for tf, days in days_per_tf.items():
            done += 1
            print(f"\n[{done}/{total}] {sym}/{tf} ({days}d)")
            try:
                fetch_klines(sym, tf, days)
            except Exception as e:
                print(f"  FAILED: {e}")


if __name__ == "__main__":
    from . import SYMBOLS

    fetch_all_symbols(
        SYMBOLS,
        {
            "1d": 365,    # full year for HTF context
            "4h": 180,    # 6 months for swing structure
            "1h": 90,     # 3 months for primary TF
            "15m": 30,    # 1 month for triggers
        },
    )
