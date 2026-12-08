"""Refresh 4H Binance USD-M futures candles for backtests.

Public market data only. No API keys, no account access, no execution.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import ccxt
import pandas as pd


REPORTS_DIR = Path(__file__).parent / "reports"


def fetch_symbol(exchange: ccxt.Exchange, coin: str, limit: int) -> pd.DataFrame:
    pair = f"{coin}/USDT:USDT"
    rows = exchange.fetch_ohlcv(pair, timeframe="4h", limit=limit)
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])
    df["ts"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    return df.drop_duplicates(subset="ts").sort_values("ts").reset_index(drop=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Refresh Binance 4H futures CSV cache.")
    parser.add_argument("--symbols", default="BTC,SOL,AVAX,TON,SUI,ONDO")
    parser.add_argument("--limit", type=int, default=1500)
    parser.add_argument("--out-dir", default=str(REPORTS_DIR))
    args = parser.parse_args()

    exchange = ccxt.binanceusdm({"enableRateLimit": True})
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for coin in [s.strip().upper() for s in args.symbols.split(",") if s.strip()]:
        df = fetch_symbol(exchange, coin, args.limit)
        out = out_dir / f"history_{coin}_USDT_USDT_4h.csv"
        df.to_csv(out, index=False)
        print(f"{coin}: {len(df)} bars {df['ts'].iloc[0]} -> {df['ts'].iloc[-1]} saved {out}")
        time.sleep(0.25)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
