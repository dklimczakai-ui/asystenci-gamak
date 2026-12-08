"""Derivatives Backtest Lab.

Backtests funding/open-interest hypotheses on Binance USD-M futures data.
Public data only. No keys, no execution.
"""
from __future__ import annotations

import argparse
import csv
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Any

import numpy as np
import pandas as pd
import requests

import strategy_backtest_lab as base


BINANCE = "https://fapi.binance.com"
OUT_DIR = Path(__file__).parents[1] / "materialy" / "raporty" / "derivatives_lab"


@dataclass(frozen=True)
class DerivParams:
    atr_mult: float
    rr: float
    max_hold: int


def get_json(endpoint: str, params: dict[str, Any]) -> Any:
    r = requests.get(f"{BINANCE}{endpoint}", params=params, timeout=20)
    r.raise_for_status()
    return r.json()


def fetch_derivatives(symbol: str) -> pd.DataFrame:
    pair = f"{symbol}USDT"
    funding = get_json("/fapi/v1/fundingRate", {"symbol": pair, "limit": 1000})
    oi = get_json("/futures/data/openInterestHist", {"symbol": pair, "period": "4h", "limit": 500})
    f = pd.DataFrame(funding)
    o = pd.DataFrame(oi)
    frames = []
    if not f.empty:
        f["ts"] = pd.to_datetime(f["fundingTime"], unit="ms", utc=True)
        f["funding_rate"] = pd.to_numeric(f["fundingRate"], errors="coerce")
        frames.append(f[["ts", "funding_rate"]])
    if not o.empty:
        o["ts"] = pd.to_datetime(o["timestamp"], unit="ms", utc=True)
        o["open_interest_value"] = pd.to_numeric(o["sumOpenInterestValue"], errors="coerce")
        frames.append(o[["ts", "open_interest_value"]])
    if not frames:
        return pd.DataFrame(columns=["ts", "funding_rate", "open_interest_value"])
    out = frames[0]
    for frame in frames[1:]:
        out = pd.merge_asof(out.sort_values("ts"), frame.sort_values("ts"), on="ts", direction="nearest", tolerance=pd.Timedelta("4h"))
    return out.sort_values("ts").reset_index(drop=True)


def add_derivatives(df: pd.DataFrame, deriv: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    deriv = deriv.copy()
    df["ts"] = pd.to_datetime(df["ts"], utc=True).astype("datetime64[ms, UTC]")
    deriv["ts"] = pd.to_datetime(deriv["ts"], utc=True).astype("datetime64[ms, UTC]")
    merged = pd.merge_asof(df.sort_values("ts"), deriv.sort_values("ts"), on="ts", direction="backward")
    merged["funding_rate"] = merged["funding_rate"].ffill().fillna(0.0)
    merged["open_interest_value"] = merged["open_interest_value"].ffill()
    merged["funding_mean60"] = merged["funding_rate"].rolling(60).mean()
    merged["funding_std60"] = merged["funding_rate"].rolling(60).std()
    merged["funding_z"] = (merged["funding_rate"] - merged["funding_mean60"]) / merged["funding_std60"].replace(0, np.nan)
    merged["oi_chg20"] = merged["open_interest_value"] / merged["open_interest_value"].shift(20) - 1
    return merged


def sig_funding_contra(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    if row["funding_z"] > 1.25 and row["close"] < row["ema50"]:
        return "SHORT"
    if row["funding_z"] < -1.25 and row["close"] > row["ema50"]:
        return "LONG"
    return None


def sig_oi_funding_trend(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    if row["oi_chg20"] > 0.08 and row["funding_rate"] > 0 and row["close"] < row["ema50"]:
        return "SHORT"
    if row["oi_chg20"] > 0.08 and row["funding_rate"] < 0 and row["close"] > row["ema50"]:
        return "LONG"
    return None


def sig_crowded_sweep(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    if row["high"] > row["hi20"] and row["close"] < row["hi20"] and row["funding_rate"] > 0 and row["oi_chg20"] > 0:
        return "SHORT"
    if row["low"] < row["lo20"] and row["close"] > row["lo20"] and row["funding_rate"] < 0 and row["oi_chg20"] > 0:
        return "LONG"
    return None


SIGNALS: dict[str, Callable[[pd.DataFrame, int], str | None]] = {
    "funding_contra": sig_funding_contra,
    "oi_funding_trend": sig_oi_funding_trend,
    "crowded_sweep": sig_crowded_sweep,
}


def simulate(df: pd.DataFrame, symbol: str, name: str, fn: Callable[[pd.DataFrame, int], str | None], params: DerivParams, fee_r: float) -> list[base.Trade]:
    return base.simulate_symbol(
        df,
        symbol,
        name,
        fn,
        base.Params(params.atr_mult, params.rr, params.max_hold),
        fee_r,
    )


def metrics(trades: list[base.Trade]) -> dict:
    return base.metrics(trades)


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = sorted({k for row in rows for k in row})
    with path.open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Backtest Binance funding/OI hypotheses.")
    parser.add_argument("--symbols", default="BTC,SOL,SUI,AVAX,TON,ONDO")
    parser.add_argument("--fee-r", type=float, default=0.08)
    parser.add_argument("--train-ratio", type=float, default=0.7)
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()

    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    params_grid = [
        DerivParams(1.0, 2.0, 12),
        DerivParams(1.5, 2.0, 18),
        DerivParams(1.5, 3.0, 18),
        DerivParams(2.0, 2.0, 18),
    ]

    data: dict[str, pd.DataFrame] = {}
    split_ts = None
    split_start = None
    for sym in symbols:
        df = base.load_history(sym)
        deriv = fetch_derivatives(sym)
        data[sym] = add_derivatives(df, deriv)
        if split_ts is None:
            split_start, split_ts = base.split_train_test(data[sym], args.train_ratio)
        time.sleep(0.2)

    summary = []
    all_test = []
    for name, fn in SIGNALS.items():
        best = None
        for params in params_grid:
            train = []
            for sym, df in data.items():
                train.extend(base.filter_trades(simulate(df, sym, name, fn, params, args.fee_r), split_start, split_ts))
            m = metrics(train)
            score = float(m["avg_r"]) * min(1.0, int(m["trades"]) / 30)
            if int(m["trades"]) < 10:
                score -= 1
            if best is None or score > best[0]:
                best = (score, params, train)
        if best is None:
            continue
        _, params, train = best
        test = []
        for sym, df in data.items():
            test.extend(base.filter_trades(simulate(df, sym, name, fn, params, args.fee_r), split_ts, None))
        all_test.extend(test)
        summary.append({
            "strategy": name,
            "atr_mult": params.atr_mult,
            "rr": params.rr,
            "max_hold": params.max_hold,
            "test_start": str(split_ts),
            **{f"train_{k}": v for k, v in metrics(train).items()},
            **{f"test_{k}": v for k, v in metrics(test).items()},
        })

    out = Path(args.out_dir)
    write_csv(out / "summary.csv", summary)
    write_csv(out / "oos_trades.csv", [base.trade_to_row(t) for t in all_test])
    print("DERIVATIVES OOS SUMMARY")
    for row in sorted(summary, key=lambda r: (r["test_avg_r"], r["test_net_r"]), reverse=True):
        print(row)
    print(f"saved={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
