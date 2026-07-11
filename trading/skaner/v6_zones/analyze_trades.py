"""Inspect individual trades from v6 backtest.

Shows top 10 wins, top 10 losses across 8 symbols, with confluence detail.
Helps understand WHEN strategy works vs fails.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))

from v6_zones import SYMBOLS
from v6_zones.backtest_v6 import _backtest_v6_symbol


def collect_all_trades(symbols: list[str], test_days: int = 30) -> pd.DataFrame:
    """Run backtest and collect all trades across symbols."""
    rows = []
    for sym in symbols:
        try:
            trades, _ = _backtest_v6_symbol(sym, test_days=test_days)
        except Exception as e:
            print(f"[{sym}] failed: {e}")
            continue
        for t in trades:
            rows.append({
                "symbol": t.symbol,
                "direction": t.direction,
                "entry_ts": t.entry_ts,
                "entry": t.entry_price,
                "sl": t.sl,
                "tp": t.tp,
                "exit_ts": t.exit_ts,
                "exit": t.exit_price,
                "outcome": t.outcome,
                "pnl_r": t.pnl_r,
                "bars_held": t.bars_held,
                "score": t.confluence_score,
                "n_tools": t.n_tools,
                "sources": t.sources,
            })
    return pd.DataFrame(rows)


def print_trade(t: pd.Series, idx: int):
    pct = (t["exit"] - t["entry"]) / t["entry"] * 100
    if t["direction"] == "SHORT":
        pct = -pct
    print(f"\n#{idx} [{t['symbol']:6s}] {t['direction']:5s}  R={t['pnl_r']:+.2f}  ({t['outcome']})  held {int(t['bars_held'])}h  move {pct:+.2f}%")
    print(f"    Entry {t['entry_ts']}  ${t['entry']:.4f}")
    print(f"    Exit  {t['exit_ts']}  ${t['exit']:.4f}")
    print(f"    SL ${t['sl']:.4f} | TP ${t['tp']:.4f}")
    print(f"    Confluence score={t['score']:.2f}  tools={int(t['n_tools'])}  sources={t['sources']}")


if __name__ == "__main__":
    print("Collecting all trades from 8-symbol 30d backtest...\n")
    df = collect_all_trades(SYMBOLS, test_days=30)
    df = df.sort_values("pnl_r", ascending=False).reset_index(drop=True)

    print(f"\nTotal trades: {len(df)}")
    print(f"Mean R: {df['pnl_r'].mean():+.3f}")
    print(f"Median R: {df['pnl_r'].median():+.3f}")
    print(f"\nDistribution by outcome:")
    print(df["outcome"].value_counts().to_string())

    print("\n" + "=" * 70)
    print("TOP 10 WINS")
    print("=" * 70)
    for i, (_, t) in enumerate(df.head(10).iterrows(), 1):
        print_trade(t, i)

    print("\n\n" + "=" * 70)
    print("TOP 10 LOSSES")
    print("=" * 70)
    for i, (_, t) in enumerate(df.tail(10).iterrows(), 1):
        print_trade(t, i)

    # By source pattern analysis
    print("\n\n" + "=" * 70)
    print("AGGREGATE BY DOMINANT SOURCE COMBO")
    print("=" * 70)
    df["source_set"] = df["sources"].apply(lambda s: ",".join(sorted(s.split(","))))
    by_combo = df.groupby("source_set").agg(
        n=("pnl_r", "count"),
        mean_r=("pnl_r", "mean"),
        wins=("pnl_r", lambda x: (x > 0).sum()),
    ).sort_values("n", ascending=False)
    by_combo["wr"] = by_combo["wins"] / by_combo["n"] * 100
    print(by_combo.head(15).round(3).to_string())
