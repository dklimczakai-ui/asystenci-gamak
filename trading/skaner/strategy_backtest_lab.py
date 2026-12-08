"""Strategy Backtest Lab.

Tests new hypotheses on cached 4H crypto futures data. This is deliberately
simple and conservative:
- signal on bar close,
- entry on next bar open,
- SL wins tie when TP and SL are hit in the same candle,
- fee/slippage cost is subtracted in R units,
- train/test split is chronological.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

import numpy as np
import pandas as pd


REPORTS_DIR = Path(__file__).parent / "reports"
OUT_DIR = Path(__file__).parents[1] / "materialy" / "raporty" / "strategy_lab"


@dataclass(frozen=True)
class Params:
    atr_mult: float
    rr: float
    max_hold: int


@dataclass
class Trade:
    strategy: str
    symbol: str
    direction: str
    entry_ts: str
    exit_ts: str
    entry: float
    sl: float
    tp: float
    pnl_r: float
    outcome: str
    hold_bars: int
    params: Params


def load_history(symbol: str) -> pd.DataFrame:
    path = REPORTS_DIR / f"history_{symbol}_USDT_USDT_4h.csv"
    if not path.exists():
        raise FileNotFoundError(path)
    df = pd.read_csv(path)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return add_indicators(df.sort_values("ts").reset_index(drop=True))


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    close = out["close"]
    high = out["high"]
    low = out["low"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["atr14"] = tr.rolling(14).mean()
    for n in (20, 50, 100, 200):
        out[f"ema{n}"] = close.ewm(span=n, adjust=False).mean()
    out["vol20"] = out["volume"].rolling(20).mean()
    out["hi20"] = high.shift(1).rolling(20).max()
    out["lo20"] = low.shift(1).rolling(20).min()
    out["hi50"] = high.shift(1).rolling(50).max()
    out["lo50"] = low.shift(1).rolling(50).min()
    out["ret20"] = close / close.shift(20) - 1
    out["range_pct"] = (high - low) / close
    out["range20"] = out["range_pct"].rolling(20).mean()
    out["range20_q25_120"] = out["range20"].rolling(120).quantile(0.25)
    return out


def align_btc_regime(df: pd.DataFrame, btc: pd.DataFrame) -> pd.DataFrame:
    regime = btc[["ts", "close", "ema200", "ema50", "ret20"]].rename(
        columns={
            "close": "btc_close",
            "ema200": "btc_ema200",
            "ema50": "btc_ema50",
            "ret20": "btc_ret20",
        }
    )
    merged = pd.merge_asof(df.sort_values("ts"), regime.sort_values("ts"), on="ts", direction="backward")
    merged["btc_bull"] = (merged["btc_close"] > merged["btc_ema200"]) & (merged["btc_ret20"] > 0)
    merged["btc_bear"] = (merged["btc_close"] < merged["btc_ema200"]) & (merged["btc_ret20"] < 0)
    return merged


def signal_trend_pullback(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    if row["close"] > row["ema200"] and row["ema50"] > row["ema200"] and row["low"] <= row["ema20"] < row["close"]:
        if bool(row.get("btc_bull", True)):
            return "LONG"
    if row["close"] < row["ema200"] and row["ema50"] < row["ema200"] and row["high"] >= row["ema20"] > row["close"]:
        if bool(row.get("btc_bear", True)):
            return "SHORT"
    return None


def signal_breakout(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    vol_ok = row["volume"] > row["vol20"] * 1.2
    if vol_ok and row["close"] > row["hi20"] and row["close"] > row["ema50"]:
        if bool(row.get("btc_bull", True)):
            return "LONG"
    if vol_ok and row["close"] < row["lo20"] and row["close"] < row["ema50"]:
        if bool(row.get("btc_bear", True)):
            return "SHORT"
    return None


def signal_squeeze_breakout(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    prev = df.iloc[i - 1]
    squeeze = prev["range20"] < prev["range20_q25_120"]
    expansion = row["range_pct"] > row["range20"] * 1.4 and row["volume"] > row["vol20"] * 1.1
    if squeeze and expansion and row["close"] > row["hi20"] and bool(row.get("btc_bull", True)):
        return "LONG"
    if squeeze and expansion and row["close"] < row["lo20"] and bool(row.get("btc_bear", True)):
        return "SHORT"
    return None


def signal_liquidity_sweep(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    body_up = row["close"] > row["open"]
    body_down = row["close"] < row["open"]
    if row["low"] < row["lo20"] and row["close"] > row["lo20"] and body_up:
        if row["close"] > row["ema200"] or bool(row.get("btc_bull", True)):
            return "LONG"
    if row["high"] > row["hi20"] and row["close"] < row["hi20"] and body_down:
        if row["close"] < row["ema200"] or bool(row.get("btc_bear", True)):
            return "SHORT"
    return None


def signal_mean_reversion_extreme(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    z = (row["close"] - row["ema50"]) / row["atr14"]
    if z < -2.5 and row["close"] > row["ema200"] and bool(row.get("btc_bull", True)):
        return "LONG"
    if z > 2.5 and row["close"] < row["ema200"] and bool(row.get("btc_bear", True)):
        return "SHORT"
    return None


STRATEGIES: dict[str, Callable[[pd.DataFrame, int], str | None]] = {
    "trend_pullback": signal_trend_pullback,
    "breakout_volume": signal_breakout,
    "squeeze_breakout": signal_squeeze_breakout,
    "liquidity_sweep": signal_liquidity_sweep,
    "mean_reversion_extreme": signal_mean_reversion_extreme,
}


def simulate_symbol(
    df: pd.DataFrame,
    symbol: str,
    strategy_name: str,
    signal_fn: Callable[[pd.DataFrame, int], str | None],
    params: Params,
    fee_r: float,
) -> list[Trade]:
    trades: list[Trade] = []
    i = 220
    while i < len(df) - params.max_hold - 1:
        direction = signal_fn(df, i)
        if direction is None:
            i += 1
            continue

        entry_bar = df.iloc[i + 1]
        signal_bar = df.iloc[i]
        entry = float(entry_bar["open"])
        atr = float(signal_bar["atr14"])
        if not np.isfinite(atr) or atr <= 0 or entry <= 0:
            i += 1
            continue

        risk = params.atr_mult * atr
        if direction == "LONG":
            sl = entry - risk
            tp = entry + risk * params.rr
        else:
            sl = entry + risk
            tp = entry - risk * params.rr

        exit_ts = str(entry_bar["ts"])
        outcome = "TIME"
        pnl_r = 0.0
        hold_bars = 0
        for j in range(i + 1, min(len(df), i + 1 + params.max_hold)):
            bar = df.iloc[j]
            hold_bars = j - i
            high = float(bar["high"])
            low = float(bar["low"])
            if direction == "LONG":
                hit_sl = low <= sl
                hit_tp = high >= tp
                if hit_sl:
                    pnl_r = -1.0
                    outcome = "SL"
                    exit_ts = str(bar["ts"])
                    break
                if hit_tp:
                    pnl_r = params.rr
                    outcome = "TP"
                    exit_ts = str(bar["ts"])
                    break
            else:
                hit_sl = high >= sl
                hit_tp = low <= tp
                if hit_sl:
                    pnl_r = -1.0
                    outcome = "SL"
                    exit_ts = str(bar["ts"])
                    break
                if hit_tp:
                    pnl_r = params.rr
                    outcome = "TP"
                    exit_ts = str(bar["ts"])
                    break

        if outcome == "TIME":
            close = float(df.iloc[min(len(df) - 1, i + params.max_hold)]["close"])
            if direction == "LONG":
                pnl_r = (close - entry) / risk
            else:
                pnl_r = (entry - close) / risk
            pnl_r = max(-1.0, min(params.rr, pnl_r))
            exit_ts = str(df.iloc[min(len(df) - 1, i + params.max_hold)]["ts"])

        pnl_r -= fee_r
        trades.append(
            Trade(
                strategy=strategy_name,
                symbol=symbol,
                direction=direction,
                entry_ts=str(entry_bar["ts"]),
                exit_ts=exit_ts,
                entry=entry,
                sl=sl,
                tp=tp,
                pnl_r=round(float(pnl_r), 4),
                outcome=outcome,
                hold_bars=hold_bars,
                params=params,
            )
        )
        i += max(2, hold_bars)
    return trades


def metrics(trades: list[Trade]) -> dict[str, float | int | str]:
    if not trades:
        return {"trades": 0, "net_r": 0.0, "avg_r": 0.0, "win_rate": 0.0, "max_dd_r": 0.0, "profit_factor": 0.0}
    pnl = [t.pnl_r for t in trades]
    wins = [x for x in pnl if x > 0]
    losses = [x for x in pnl if x < 0]
    eq = np.cumsum(pnl)
    peak = np.maximum.accumulate(eq)
    dd = eq - peak
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    return {
        "trades": len(trades),
        "net_r": round(float(sum(pnl)), 4),
        "avg_r": round(float(np.mean(pnl)), 4),
        "median_r": round(float(np.median(pnl)), 4),
        "win_rate": round(len(wins) / len(trades) * 100, 2),
        "max_dd_r": round(float(dd.min()), 4),
        "profit_factor": round(gross_win / gross_loss, 4) if gross_loss > 0 else 999.0,
    }


def split_train_test(df: pd.DataFrame, train_ratio: float) -> tuple[pd.Timestamp, pd.Timestamp]:
    timestamps = df["ts"].sort_values().reset_index(drop=True)
    split_idx = int(len(timestamps) * train_ratio)
    return timestamps.iloc[0], timestamps.iloc[split_idx]


def filter_trades(trades: list[Trade], start: pd.Timestamp, end: pd.Timestamp | None = None) -> list[Trade]:
    out = []
    for t in trades:
        ts = pd.Timestamp(t.entry_ts)
        if ts >= start and (end is None or ts < end):
            out.append(t)
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = sorted({k for row in rows for k in row})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def trade_to_row(t: Trade) -> dict:
    return {
        "strategy": t.strategy,
        "symbol": t.symbol,
        "direction": t.direction,
        "entry_ts": t.entry_ts,
        "exit_ts": t.exit_ts,
        "entry": t.entry,
        "sl": t.sl,
        "tp": t.tp,
        "pnl_r": t.pnl_r,
        "outcome": t.outcome,
        "hold_bars": t.hold_bars,
        "atr_mult": t.params.atr_mult,
        "rr": t.params.rr,
        "max_hold": t.params.max_hold,
    }


def run(symbols: list[str], fee_r: float, train_ratio: float, fast: bool) -> tuple[list[dict], list[Trade]]:
    btc = load_history("BTC")
    data = {}
    for symbol in symbols:
        df = load_history(symbol)
        data[symbol] = align_btc_regime(df, btc)

    if fast:
        params_grid = [
            Params(atr_mult=1.5, rr=2.0, max_hold=12),
            Params(atr_mult=1.5, rr=3.0, max_hold=18),
            Params(atr_mult=2.0, rr=2.0, max_hold=18),
        ]
    else:
        params_grid = [
            Params(atr_mult=atr, rr=rr, max_hold=hold)
            for atr in (1.0, 1.5, 2.0)
            for rr in (1.5, 2.0, 3.0)
            for hold in (6, 12, 18)
        ]
    split_start, split_ts = split_train_test(data[symbols[0]], train_ratio)

    summary: list[dict] = []
    all_oos_trades: list[Trade] = []
    for strategy_name, signal_fn in STRATEGIES.items():
        best: tuple[float, Params, list[Trade]] | None = None
        for params in params_grid:
            train_trades: list[Trade] = []
            for symbol, df in data.items():
                trades = simulate_symbol(df, symbol, strategy_name, signal_fn, params, fee_r)
                train_trades.extend(filter_trades(trades, split_start, split_ts))
            m = metrics(train_trades)
            score = float(m["avg_r"]) * min(1.0, int(m["trades"]) / 50)
            if int(m["trades"]) < 20:
                score -= 1.0
            if best is None or score > best[0]:
                best = (score, params, train_trades)

        if best is None:
            continue
        _, best_params, train_trades = best
        test_trades: list[Trade] = []
        for symbol, df in data.items():
            trades = simulate_symbol(df, symbol, strategy_name, signal_fn, best_params, fee_r)
            test_trades.extend(filter_trades(trades, split_ts, None))
        train_m = metrics(train_trades)
        test_m = metrics(test_trades)
        row = {
            "strategy": strategy_name,
            "atr_mult": best_params.atr_mult,
            "rr": best_params.rr,
            "max_hold": best_params.max_hold,
            "train_start": str(split_start),
            "test_start": str(split_ts),
            **{f"train_{k}": v for k, v in train_m.items()},
            **{f"test_{k}": v for k, v in test_m.items()},
        }
        summary.append(row)
        all_oos_trades.extend(test_trades)

    return sorted(summary, key=lambda r: (r["test_avg_r"], r["test_net_r"]), reverse=True), all_oos_trades


def main() -> int:
    parser = argparse.ArgumentParser(description="Backtest new strategy hypotheses on cached 4H data.")
    parser.add_argument("--symbols", default="BTC,SOL,SUI,AVAX,TON,ONDO,PENDLE,CRV,JUP,TAO")
    parser.add_argument("--fee-r", type=float, default=0.08, help="Round-trip cost approximation in R")
    parser.add_argument("--train-ratio", type=float, default=0.7)
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    parser.add_argument("--full-grid", action="store_true", help="Run full parameter grid")
    args = parser.parse_args()

    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    summary, trades = run(symbols, fee_r=args.fee_r, train_ratio=args.train_ratio, fast=not args.full_grid)
    out_dir = Path(args.out_dir)
    write_csv(out_dir / "summary.csv", summary)
    write_csv(out_dir / "oos_trades.csv", [trade_to_row(t) for t in trades])

    print("OUT-OF-SAMPLE SUMMARY")
    for row in summary:
        print(row)
    print(f"saved={out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
