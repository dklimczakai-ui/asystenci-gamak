"""Binance public aggTrades downloader.

URL pattern:
  https://data.binance.vision/data/futures/um/daily/aggTrades/{SYMBOL}/{SYMBOL}-aggTrades-{YYYY-MM-DD}.zip

Each zip contains CSV with columns:
  agg_trade_id, price, quantity, first_trade_id, last_trade_id, timestamp, is_buyer_maker

Daily file size: 30-200MB compressed for active perps.

Cache outside the code package in aggtrades/{SYMBOL}/{date}.parquet.
"""
from __future__ import annotations

import io
import os
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

_TRADING_DIR = Path(__file__).resolve().parents[2]
_LOCAL_DATA_ROOT = _TRADING_DIR / "materialy" / "dane_rynkowe" / "v6_zones"
_DEFAULT_DATA_ROOT = _LOCAL_DATA_ROOT if (_TRADING_DIR / "materialy").exists() else Path(__file__).parent / "data"
DATA_DIR = Path(os.getenv("V6_MARKET_DATA_DIR", str(_DEFAULT_DATA_ROOT))) / "aggtrades"
DATA_DIR.mkdir(parents=True, exist_ok=True)

BINANCE_BASE = "https://data.binance.vision/data/futures/um/daily/aggTrades"


def _binance_symbol(symbol: str) -> str:
    """BTC -> BTCUSDT (Binance USDT-margined perp)."""
    return f"{symbol}USDT"


def _date_str(d: datetime) -> str:
    return d.strftime("%Y-%m-%d")


def _cache_path(symbol: str, date: datetime) -> Path:
    sym_dir = DATA_DIR / symbol
    sym_dir.mkdir(parents=True, exist_ok=True)
    return sym_dir / f"{_date_str(date)}.parquet"


def fetch_day(symbol: str, date: datetime, force: bool = False) -> pd.DataFrame:
    """Download one day of aggTrades, cache to parquet.

    Returns DataFrame with columns:
      ts (UTC datetime), price, qty, is_buyer_maker (bool)
    """
    cache = _cache_path(symbol, date)
    if cache.exists() and not force:
        return pd.read_parquet(cache)

    bs = _binance_symbol(symbol)
    url = f"{BINANCE_BASE}/{bs}/{bs}-aggTrades-{_date_str(date)}.zip"
    print(f"  [{symbol}] downloading {_date_str(date)}... ", end="", flush=True)
    try:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
    except Exception as e:
        print(f"FAIL ({e})")
        return pd.DataFrame()

    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
        csv_name = zf.namelist()[0]
        with zf.open(csv_name) as f:
            # Some daily dumps have a header row, some don't. Detect:
            first_line = f.read(200).decode("utf-8", errors="ignore")
            has_header = any(c.isalpha() for c in first_line.split(",")[1])
        with zf.open(csv_name) as f:
            df = pd.read_csv(
                f,
                header=0 if has_header else None,
                names=[
                    "agg_id", "price", "qty",
                    "first_id", "last_id",
                    "ts_ms", "is_buyer_maker",
                ],
                skiprows=1 if has_header else 0,
            )
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["qty"] = pd.to_numeric(df["qty"], errors="coerce")
    df["ts_ms"] = pd.to_numeric(df["ts_ms"], errors="coerce")
    df["is_buyer_maker"] = df["is_buyer_maker"].astype(str).str.lower().isin(["true", "1"])
    df = df.dropna(subset=["price", "qty", "ts_ms"]).reset_index(drop=True)

    df["ts"] = pd.to_datetime(df["ts_ms"], unit="ms", utc=True)
    df = df[["ts", "price", "qty", "is_buyer_maker"]].reset_index(drop=True)
    df.to_parquet(cache, compression="snappy")
    size_mb = cache.stat().st_size / (1024 * 1024)
    print(f"OK ({len(df):,} trades, {size_mb:.1f} MB)")
    return df


def fetch_range(symbol: str, days: int, end_date: datetime | None = None) -> list[Path]:
    """Fetch last N days of aggTrades for symbol. Returns list of cache paths."""
    if end_date is None:
        end_date = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        end_date = end_date - timedelta(days=1)  # yesterday is latest available

    paths: list[Path] = []
    print(f"\n[{symbol}] fetching {days} days ending {_date_str(end_date)}")
    for i in range(days):
        d = end_date - timedelta(days=days - 1 - i)
        try:
            fetch_day(symbol, d)
            paths.append(_cache_path(symbol, d))
        except Exception as e:
            print(f"  ERROR {_date_str(d)}: {e}")
        time.sleep(0.3)  # be nice to data.binance.vision
    return paths


def load_range(symbol: str, days: int, end_date: datetime | None = None) -> pd.DataFrame:
    """Load aggTrades for last N days from cache. Concatenated DataFrame."""
    if end_date is None:
        end_date = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        end_date = end_date - timedelta(days=1)

    dfs: list[pd.DataFrame] = []
    for i in range(days):
        d = end_date - timedelta(days=days - 1 - i)
        cache = _cache_path(symbol, d)
        if cache.exists():
            dfs.append(pd.read_parquet(cache))
    if not dfs:
        return pd.DataFrame()
    return pd.concat(dfs, ignore_index=True)


if __name__ == "__main__":
    # Phase B MVP: 7 days × 4 symbols
    SYMBOLS_OF = ["BTC", "SOL", "AVAX", "ONDO"]
    for sym in SYMBOLS_OF:
        fetch_range(sym, days=7)
