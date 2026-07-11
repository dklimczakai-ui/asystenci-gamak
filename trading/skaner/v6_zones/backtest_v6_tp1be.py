"""Backtest variant: TP1 partial close + BE move.

Compares two execution modes on identical entries:
  A) BASELINE — single TP @ structural target, single SL
  B) TP1+BE   — TP1 @ +1R close 50%, after TP1 move SL to entry, TP2 @ structural close 50%

Both share identical entry logic (zones + trigger). Differences only in exit handling.

PnL per trade (in R units):
  BASELINE:
    TP hit:     +structural_RR  (np. +2.0, +2.4, +3.5...)
    SL hit:     -1.0
    expiry:     pro-rated based on close vs entry

  TP1+BE:
    TP1 not hit + SL: -1.0  (same as baseline)
    TP1 hit only + BE: +0.5  (locked half profit, BE wash on rest)
    TP1 hit + TP2 hit: +0.5 + 0.5*structural_RR  (e.g. for RR=2 → +1.5R)
    expiry: pro-rated
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))

from v6_zones.data_fetcher import load_klines
from v6_zones.zones.order_blocks import find_order_blocks, _atr
from v6_zones.zones.vwap_anchored import compute_anchored_vwap, vwap_zones_at_time
from v6_zones.zones.htf_levels import htf_levels_at_time
from v6_zones.zones.fibonacci import fibo_zones_at_time
from v6_zones.zones.volume_profile import vp_zones_at_time
from v6_zones.entry_triggers import find_trigger
from v6_zones.confluence_scorer import score_confluence


@dataclass
class TradeOutcome:
    symbol: str
    direction: str
    entry_ts: pd.Timestamp
    entry: float
    sl_orig: float
    tp_orig: float
    rr_orig: float
    # Baseline outcome
    baseline_exit_ts: pd.Timestamp = None
    baseline_outcome: str = "open"  # tp/sl/expiry
    baseline_r: float = 0.0
    # TP1+BE outcome
    tp1_be_exit_ts: pd.Timestamp = None
    tp1_be_outcome: str = "open"  # tp1_only_be / tp1_tp2 / sl / expiry
    tp1_be_r: float = 0.0
    bars_held_baseline: int = 0
    bars_held_tp1_be: int = 0


def _backtest_compare_symbol(
    symbol: str,
    test_days: int = 30,
    min_confluence_score: float = 1.5,
    min_unique_tools: int = 2,
    min_rr: float = 2.0,
    max_hold_bars: int = 48,
    in_zone_proximity: float = 0.003,
) -> tuple[list[TradeOutcome], dict, dict]:
    df_1h = load_klines(symbol, "1h").sort_values("ts").reset_index(drop=True)
    df_1d = load_klines(symbol, "1d").sort_values("ts").reset_index(drop=True)
    test_start_ts = df_1h.iloc[-1]["ts"] - pd.Timedelta(days=test_days)
    test_idx_start = df_1h[df_1h["ts"] >= test_start_ts].index.min()

    ob_zones = find_order_blocks(df_1h)
    vwap_d_df = compute_anchored_vwap(df_1h, "daily")
    vwap_w_df = compute_anchored_vwap(df_1h, "weekly")
    atr_series = _atr(df_1h)

    trades: list[TradeOutcome] = []
    open_baseline: list[dict] = []
    open_tp1be: list[dict] = []  # parallel sim
    max_open = 5

    def make_open_record(t: TradeOutcome) -> dict:
        risk = abs(t.entry - t.sl_orig)
        if t.direction == "LONG":
            tp1 = t.entry + risk      # +1R
        else:
            tp1 = t.entry - risk
        return {
            "trade": t,
            "tp1_hit": False,
            "be_sl": t.sl_orig,        # for BE variant: starts as orig SL, becomes entry after TP1
            "bars": 0,
            "closed": False,
            "tp1_price": tp1,
        }

    for i in range(int(test_idx_start), len(df_1h)):
        bar = df_1h.iloc[i]
        ts = bar["ts"]
        close = float(bar["close"])
        atr = atr_series.iloc[i] if i < len(atr_series) else 0
        if pd.isna(atr) or atr <= 0:
            continue
        high = float(bar["high"])
        low = float(bar["low"])

        # --- Update open trades for BOTH variants ---
        new_baseline: list[dict] = []
        for r in open_baseline:
            r["bars"] += 1
            t: TradeOutcome = r["trade"]
            done = False
            if t.direction == "LONG":
                if low <= t.sl_orig:
                    t.baseline_exit_ts = ts; t.baseline_outcome = "sl"; t.baseline_r = -1.0
                    t.bars_held_baseline = r["bars"]; done = True
                elif high >= t.tp_orig:
                    t.baseline_exit_ts = ts; t.baseline_outcome = "tp"
                    t.baseline_r = (t.tp_orig - t.entry) / (t.entry - t.sl_orig)
                    t.bars_held_baseline = r["bars"]; done = True
            else:
                if high >= t.sl_orig:
                    t.baseline_exit_ts = ts; t.baseline_outcome = "sl"; t.baseline_r = -1.0
                    t.bars_held_baseline = r["bars"]; done = True
                elif low <= t.tp_orig:
                    t.baseline_exit_ts = ts; t.baseline_outcome = "tp"
                    t.baseline_r = (t.entry - t.tp_orig) / (t.sl_orig - t.entry)
                    t.bars_held_baseline = r["bars"]; done = True
            if not done and r["bars"] >= max_hold_bars:
                t.baseline_exit_ts = ts; t.baseline_outcome = "expiry"
                if t.direction == "LONG":
                    t.baseline_r = (close - t.entry) / (t.entry - t.sl_orig)
                else:
                    t.baseline_r = (t.entry - close) / (t.sl_orig - t.entry)
                t.bars_held_baseline = r["bars"]; done = True
            if not done:
                new_baseline.append(r)
        open_baseline = new_baseline

        new_tp1be: list[dict] = []
        for r in open_tp1be:
            r["bars"] += 1
            t: TradeOutcome = r["trade"]
            done = False
            risk = abs(t.entry - t.sl_orig)

            if t.direction == "LONG":
                # Check SL first (use current SL which may be moved to BE)
                if low <= r["be_sl"]:
                    if r["tp1_hit"]:
                        # TP1 already hit: 50% closed @ +1R, remaining 50% closed @ BE = 0R
                        # Total R = 0.5 * 1R + 0.5 * 0R = 0.5R
                        t.tp1_be_outcome = "tp1_only_be"; t.tp1_be_r = 0.5
                    else:
                        # SL hit before TP1: full -1R
                        t.tp1_be_outcome = "sl"; t.tp1_be_r = -1.0
                    t.tp1_be_exit_ts = ts; t.bars_held_tp1_be = r["bars"]; done = True
                elif high >= t.tp_orig:
                    # Hit TP2 (structural target)
                    if r["tp1_hit"]:
                        # 50% @ TP1 (+1R) + 50% @ TP2 (+structural_RR)
                        rr_tp2 = (t.tp_orig - t.entry) / risk
                        t.tp1_be_r = 0.5 * 1.0 + 0.5 * rr_tp2
                    else:
                        # Bar zoomed past TP1 directly to TP2 (rare gap)
                        rr_tp2 = (t.tp_orig - t.entry) / risk
                        t.tp1_be_r = 0.5 * 1.0 + 0.5 * rr_tp2
                    t.tp1_be_outcome = "tp1_tp2"; t.tp1_be_exit_ts = ts
                    t.bars_held_tp1_be = r["bars"]; done = True
                elif not r["tp1_hit"] and high >= r["tp1_price"]:
                    # First touch of TP1: close 50%, move SL to entry (BE)
                    r["tp1_hit"] = True
                    r["be_sl"] = t.entry
            else:  # SHORT
                if high >= r["be_sl"]:
                    if r["tp1_hit"]:
                        t.tp1_be_outcome = "tp1_only_be"; t.tp1_be_r = 0.5
                    else:
                        t.tp1_be_outcome = "sl"; t.tp1_be_r = -1.0
                    t.tp1_be_exit_ts = ts; t.bars_held_tp1_be = r["bars"]; done = True
                elif low <= t.tp_orig:
                    rr_tp2 = (t.entry - t.tp_orig) / risk
                    t.tp1_be_r = 0.5 * 1.0 + 0.5 * rr_tp2
                    t.tp1_be_outcome = "tp1_tp2"; t.tp1_be_exit_ts = ts
                    t.bars_held_tp1_be = r["bars"]; done = True
                elif not r["tp1_hit"] and low <= r["tp1_price"]:
                    r["tp1_hit"] = True
                    r["be_sl"] = t.entry

            if not done and r["bars"] >= max_hold_bars:
                t.tp1_be_exit_ts = ts; t.tp1_be_outcome = "expiry"
                if r["tp1_hit"]:
                    if t.direction == "LONG":
                        rest_r = (close - t.entry) / risk
                    else:
                        rest_r = (t.entry - close) / risk
                    t.tp1_be_r = 0.5 * 1.0 + 0.5 * rest_r
                else:
                    if t.direction == "LONG":
                        t.tp1_be_r = (close - t.entry) / risk
                    else:
                        t.tp1_be_r = (t.entry - close) / risk
                t.bars_held_tp1_be = r["bars"]; done = True
            if not done:
                new_tp1be.append(r)
        open_tp1be = new_tp1be

        # --- Detect new entry (same logic as baseline backtest_v6) ---
        if len(open_baseline) >= max_open:
            continue
        trigger = find_trigger(df_1h, i, atr_series)
        if trigger is None:
            continue
        zones: list[dict] = []
        ob_active = ob_zones[(ob_zones["ts_formed"] <= ts) & (~ob_zones["mitigated"])] if len(ob_zones) > 0 else pd.DataFrame()
        for _, ob in ob_active.iterrows():
            zones.append({"top": ob["top"], "bottom": ob["bottom"], "source": ob["source"],
                          "type": ob["type"], "strength": ob["strength"]})
        zones.extend(vwap_zones_at_time(vwap_d_df, ts))
        wkly = vwap_zones_at_time(vwap_w_df, ts)
        for z in wkly:
            z["source"] = z["source"].replace("vwap_d", "vwap_w")
        zones.extend(wkly)
        zones.extend(htf_levels_at_time(df_1h, df_1d, ts))
        zones.extend(fibo_zones_at_time(df_1h, ts))
        zones.extend(vp_zones_at_time(df_1h, ts))

        confluence = score_confluence(zones, ref_price=close,
            min_score=min_confluence_score, min_unique_tools=min_unique_tools)
        if not confluence:
            continue
        matched = None
        for cz in confluence:
            if abs(close - cz.center) / close > in_zone_proximity * 3:
                continue
            if trigger == "bull" and cz.type in ("bull", "neutral") and close <= cz.top * 1.001:
                matched = cz; break
            if trigger == "bear" and cz.type in ("bear", "neutral") and close >= cz.bottom * 0.999:
                matched = cz; break
        if matched is None:
            continue

        sl_buffer = atr * 0.5
        if trigger == "bull":
            direction = "LONG"; entry = close
            sl = matched.bottom - sl_buffer
            risk_unit = entry - sl
            if risk_unit <= 0:
                continue
            tp_cands = [c for c in confluence if c.type in ("bear", "neutral") and c.center > entry]
            tp = tp_cands[0].bottom if tp_cands else entry + risk_unit * min_rr
            if (tp - entry) / risk_unit < min_rr:
                continue
        else:
            direction = "SHORT"; entry = close
            sl = matched.top + sl_buffer
            risk_unit = sl - entry
            if risk_unit <= 0:
                continue
            tp_cands = [c for c in confluence if c.type in ("bull", "neutral") and c.center < entry]
            tp = tp_cands[0].top if tp_cands else entry - risk_unit * min_rr
            if (entry - tp) / risk_unit < min_rr:
                continue

        rr_orig = (tp - entry) / risk_unit if direction == "LONG" else (entry - tp) / risk_unit
        t = TradeOutcome(
            symbol=symbol, direction=direction, entry_ts=ts, entry=entry,
            sl_orig=sl, tp_orig=tp, rr_orig=rr_orig,
        )
        trades.append(t)
        open_baseline.append(make_open_record(t))
        open_tp1be.append(make_open_record(t))

    # Force close remaining
    last_close = df_1h.iloc[-1]["close"]
    last_ts = df_1h.iloc[-1]["ts"]
    for r in open_baseline:
        t: TradeOutcome = r["trade"]
        if t.baseline_outcome == "open":
            risk = abs(t.entry - t.sl_orig)
            if t.direction == "LONG":
                t.baseline_r = (last_close - t.entry) / risk
            else:
                t.baseline_r = (t.entry - last_close) / risk
            t.baseline_outcome = "open_at_end"; t.baseline_exit_ts = last_ts
            t.bars_held_baseline = r["bars"]
    for r in open_tp1be:
        t: TradeOutcome = r["trade"]
        if t.tp1_be_outcome == "open":
            risk = abs(t.entry - t.sl_orig)
            if r["tp1_hit"]:
                if t.direction == "LONG":
                    rest_r = (last_close - t.entry) / risk
                else:
                    rest_r = (t.entry - last_close) / risk
                t.tp1_be_r = 0.5 * 1.0 + 0.5 * rest_r
            else:
                if t.direction == "LONG":
                    t.tp1_be_r = (last_close - t.entry) / risk
                else:
                    t.tp1_be_r = (t.entry - last_close) / risk
            t.tp1_be_outcome = "open_at_end"; t.tp1_be_exit_ts = last_ts
            t.bars_held_tp1_be = r["bars"]

    # Stats
    closed = [t for t in trades if t.baseline_outcome != "open_at_end"]
    base_wins = [t for t in closed if t.baseline_r > 0]
    base_losses = [t for t in closed if t.baseline_r <= 0]
    tp1be_wins = [t for t in closed if t.tp1_be_r > 0]
    tp1be_losses = [t for t in closed if t.tp1_be_r <= 0]

    base_stats = {
        "n_closed": len(closed),
        "wins": len(base_wins),
        "wr": (len(base_wins) / len(closed) * 100) if closed else 0,
        "expectancy_r": float(np.mean([t.baseline_r for t in closed])) if closed else 0,
        "total_r": float(np.sum([t.baseline_r for t in closed])) if closed else 0,
        "tp_count": sum(1 for t in closed if t.baseline_outcome == "tp"),
        "sl_count": sum(1 for t in closed if t.baseline_outcome == "sl"),
        "expiry_count": sum(1 for t in closed if t.baseline_outcome == "expiry"),
    }
    tp1be_stats = {
        "n_closed": len(closed),
        "wins": len(tp1be_wins),
        "wr": (len(tp1be_wins) / len(closed) * 100) if closed else 0,
        "expectancy_r": float(np.mean([t.tp1_be_r for t in closed])) if closed else 0,
        "total_r": float(np.sum([t.tp1_be_r for t in closed])) if closed else 0,
        "tp1_tp2_count": sum(1 for t in closed if t.tp1_be_outcome == "tp1_tp2"),
        "tp1_be_count": sum(1 for t in closed if t.tp1_be_outcome == "tp1_only_be"),
        "sl_count": sum(1 for t in closed if t.tp1_be_outcome == "sl"),
        "expiry_count": sum(1 for t in closed if t.tp1_be_outcome == "expiry"),
    }
    base_stats["symbol"] = symbol
    tp1be_stats["symbol"] = symbol
    return trades, base_stats, tp1be_stats


def run_compare(symbols: list[str], test_days: int = 30) -> None:
    print(f"\n{'='*80}\nCOMPARE BASELINE vs TP1+BE  ({test_days} days × {len(symbols)} symbols)\n{'='*80}\n")
    base_all = []
    tp1be_all = []
    for sym in symbols:
        print(f"  [{sym}] backtesting...", end=" ", flush=True)
        try:
            _, b, t = _backtest_compare_symbol(sym, test_days=test_days)
        except Exception as e:
            print(f"FAIL: {e}")
            continue
        base_all.append(b)
        tp1be_all.append(t)
        print(f"base R={b['total_r']:+.2f}  vs  TP1BE R={t['total_r']:+.2f}  (delta {t['total_r']-b['total_r']:+.2f})")

    print()
    print(f"{'='*80}\nAGGREGATE\n{'='*80}")
    bdf = pd.DataFrame(base_all)
    tdf = pd.DataFrame(tp1be_all)
    if len(bdf) == 0:
        print("No data.")
        return

    n = bdf['n_closed'].sum()
    bR = bdf['total_r'].sum()
    tR = tdf['total_r'].sum()
    bWR = bdf['wins'].sum() / n * 100 if n else 0
    tWR = tdf['wins'].sum() / n * 100 if n else 0
    bExp = bR / n if n else 0
    tExp = tR / n if n else 0

    print(f"\n  Trades closed:    {n}")
    print(f"")
    print(f"                       BASELINE       TP1+BE         DELTA")
    print(f"  Win Rate:           {bWR:6.2f}%       {tWR:6.2f}%       {tWR-bWR:+.2f}%")
    print(f"  Expectancy/trade:   {bExp:+.3f}R       {tExp:+.3f}R       {tExp-bExp:+.3f}R")
    print(f"  Total R:            {bR:+8.2f}      {tR:+8.2f}      {tR-bR:+.2f}")
    pct = ((tR - bR) / abs(bR) * 100) if bR != 0 else 0
    print(f"  Improvement:        {pct:+.1f}% on total R")
    print()

    print(f"  Outcomes BASELINE:  TP={bdf['tp_count'].sum()}  SL={bdf['sl_count'].sum()}  expiry={bdf['expiry_count'].sum()}")
    print(f"  Outcomes TP1+BE:    TP1+TP2={tdf['tp1_tp2_count'].sum()}  TP1+BE={tdf['tp1_be_count'].sum()}  SL={tdf['sl_count'].sum()}  expiry={tdf['expiry_count'].sum()}")
    print()

    print("PER SYMBOL:")
    print(f"  {'symbol':8s}  {'base_R':>8s}  {'tp1be_R':>8s}  {'delta':>8s}")
    for b, t in zip(base_all, tp1be_all):
        print(f"  {b['symbol']:8s}  {b['total_r']:+8.2f}  {t['total_r']:+8.2f}  {t['total_r']-b['total_r']:+8.2f}")


if __name__ == "__main__":
    from v6_zones import SYMBOLS
    run_compare(SYMBOLS, test_days=30)
