"""v6.0 + Order Flow backtest — adds Gate 4 (OF confirmation) to v6 baseline.

Same logic as backtest_v6.py BUT:
  - Load per-bar OF metrics from orderflow_offline
  - Before opening a trade, call of_signal_at_bar() to confirm direction
  - If OF rejects → skip trade

Compare results vs Phase A (zones-only) to measure OF contribution.

Tested only on 4 symbols with aggTrades (BTC, SOL, AVAX, ONDO) × 7 days.
"""
from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))

from v6_zones.data_fetcher import load_klines
from v6_zones.zones.order_blocks import find_order_blocks, _atr
from v6_zones.zones.vwap_anchored import compute_anchored_vwap, vwap_zones_at_time
from v6_zones.zones.htf_levels import htf_levels_at_time
from v6_zones.entry_triggers import find_trigger
from v6_zones.confluence_scorer import score_confluence
from v6_zones.backtest_v6 import Trade
from v6_zones.orderflow_offline import build_of_bars, of_signal_at_bar


def _backtest_of_symbol(
    symbol: str,
    test_days: int = 30,
    of_days: int = 30,
    min_confluence_score: float = 1.5,
    min_unique_tools: int = 2,
    min_rr: float = 2.0,
    max_hold_bars: int = 48,
    in_zone_proximity: float = 0.003,
    cvd_lookback_bars: int = 6,
    use_of_gate: bool = True,
) -> tuple[list[Trade], dict, dict]:
    """Backtest with OF Gate 4 (or without if use_of_gate=False — for comparison)."""
    df_1h = load_klines(symbol, "1h").sort_values("ts").reset_index(drop=True)
    df_1d = load_klines(symbol, "1d").sort_values("ts").reset_index(drop=True)

    of_bars = build_of_bars(symbol, days=of_days, timeframe="1h")
    of_bars["ts"] = pd.to_datetime(of_bars["ts"], utc=True)
    of_bars = of_bars.set_index("ts")

    # Window for tested signals = last test_days
    test_start_ts = df_1h.iloc[-1]["ts"] - pd.Timedelta(days=test_days)
    test_idx_start = df_1h[df_1h["ts"] >= test_start_ts].index.min()

    ob_zones = find_order_blocks(df_1h)
    vwap_d_df = compute_anchored_vwap(df_1h, "daily")
    vwap_w_df = compute_anchored_vwap(df_1h, "weekly")
    atr_series = _atr(df_1h)

    trades: list[Trade] = []
    open_trades: list[Trade] = []
    of_rejected = 0
    of_confirmed = 0

    for i in range(int(test_idx_start), len(df_1h)):
        bar = df_1h.iloc[i]
        ts = bar["ts"]
        close = bar["close"]
        atr = atr_series.iloc[i] if i < len(atr_series) else 0
        if pd.isna(atr) or atr <= 0:
            continue

        # Update open trades
        next_open: list[Trade] = []
        for t in open_trades:
            t.bars_held += 1
            high, low = bar["high"], bar["low"]
            closed = False
            if t.direction == "LONG":
                if low <= t.sl:
                    t.exit_ts = ts; t.exit_price = t.sl; t.outcome = "sl"; t.pnl_r = -1.0
                    trades.append(t); closed = True
                elif high >= t.tp:
                    t.exit_ts = ts; t.exit_price = t.tp; t.outcome = "tp"
                    t.pnl_r = (t.tp - t.entry_price) / (t.entry_price - t.sl)
                    trades.append(t); closed = True
            else:
                if high >= t.sl:
                    t.exit_ts = ts; t.exit_price = t.sl; t.outcome = "sl"; t.pnl_r = -1.0
                    trades.append(t); closed = True
                elif low <= t.tp:
                    t.exit_ts = ts; t.exit_price = t.tp; t.outcome = "tp"
                    t.pnl_r = (t.entry_price - t.tp) / (t.sl - t.entry_price)
                    trades.append(t); closed = True
            if not closed:
                if t.bars_held >= max_hold_bars:
                    t.exit_ts = ts; t.exit_price = close; t.outcome = "expiry"
                    if t.direction == "LONG":
                        t.pnl_r = (close - t.entry_price) / (t.entry_price - t.sl)
                    else:
                        t.pnl_r = (t.entry_price - close) / (t.sl - t.entry_price)
                    trades.append(t)
                else:
                    next_open.append(t)
        open_trades = next_open

        if len(open_trades) >= 5:
            continue

        trigger = find_trigger(df_1h, i, atr_series)
        if trigger is None:
            continue

        # Zone collection (same as v6 baseline)
        zones: list[dict] = []
        ob_active = ob_zones[(ob_zones["ts_formed"] <= ts) & (~ob_zones["mitigated"])]
        for _, ob in ob_active.iterrows():
            zones.append({"top": ob["top"], "bottom": ob["bottom"], "source": ob["source"],
                          "type": ob["type"], "strength": ob["strength"]})
        zones.extend(vwap_zones_at_time(vwap_d_df, ts))
        wkly = vwap_zones_at_time(vwap_w_df, ts)
        for z in wkly:
            z["source"] = z["source"].replace("vwap_d", "vwap_w")
        zones.extend(wkly)
        zones.extend(htf_levels_at_time(df_1h, df_1d, ts))

        confluence = score_confluence(
            zones, ref_price=close,
            min_score=min_confluence_score, min_unique_tools=min_unique_tools,
        )
        if not confluence:
            continue

        matched_zone = None
        for cz in confluence:
            zone_center = cz.center
            dist_pct = abs(close - zone_center) / close
            if dist_pct > in_zone_proximity * 3:
                continue
            if trigger == "bull" and cz.type in ("bull", "neutral"):
                if close <= cz.top * 1.001:
                    matched_zone = cz; break
            if trigger == "bear" and cz.type in ("bear", "neutral"):
                if close >= cz.bottom * 0.999:
                    matched_zone = cz; break
        if matched_zone is None:
            continue

        # ---- GATE 4: ORDER FLOW CONFIRMATION ----
        if use_of_gate and ts in of_bars.index:
            of_bar = of_bars.loc[ts]
            # Get last N bars of CVD for trend
            of_history = of_bars[of_bars.index <= ts].tail(cvd_lookback_bars)
            direction = "LONG" if trigger == "bull" else "SHORT"
            confirmed, reason = of_signal_at_bar(of_bar, of_history["cvd_cumulative"], direction)
            if not confirmed:
                of_rejected += 1
                continue
            of_confirmed += 1

        # Build trade (same as baseline)
        sl_buffer = atr * 0.5
        if trigger == "bull":
            direction = "LONG"
            entry = close
            sl = matched_zone.bottom - sl_buffer
            risk = entry - sl
            if risk <= 0:
                continue
            tp_candidates = [c for c in confluence if c.type in ("bear", "neutral") and c.center > entry]
            tp = tp_candidates[0].bottom if tp_candidates else entry + risk * min_rr
            if (tp - entry) / risk < min_rr:
                continue
        else:
            direction = "SHORT"
            entry = close
            sl = matched_zone.top + sl_buffer
            risk = sl - entry
            if risk <= 0:
                continue
            tp_candidates = [c for c in confluence if c.type in ("bull", "neutral") and c.center < entry]
            tp = tp_candidates[0].top if tp_candidates else entry - risk * min_rr
            if (entry - tp) / risk < min_rr:
                continue

        trade = Trade(
            symbol=symbol, direction=direction, entry_ts=ts, entry_price=entry,
            sl=sl, tp=tp, confluence_score=matched_zone.score, n_tools=matched_zone.n_tools,
            sources=",".join(matched_zone.sources),
        )
        open_trades.append(trade)

    # Force close
    last_bar = df_1h.iloc[-1]
    for t in open_trades:
        t.exit_ts = last_bar["ts"]; t.exit_price = last_bar["close"]; t.outcome = "open_at_end"
        if t.direction == "LONG":
            t.pnl_r = (t.exit_price - t.entry_price) / (t.entry_price - t.sl)
        else:
            t.pnl_r = (t.entry_price - t.exit_price) / (t.sl - t.entry_price)
        trades.append(t)

    closed = [t for t in trades if t.outcome in ("tp", "sl", "expiry")]
    wins = [t for t in closed if t.pnl_r > 0]
    losses = [t for t in closed if t.pnl_r <= 0]
    stats = {
        "symbol": symbol,
        "trades_total": len(trades),
        "trades_closed": len(closed),
        "wins": len(wins), "losses": len(losses),
        "wr": (len(wins) / len(closed) * 100) if closed else 0,
        "expectancy_r": float(np.mean([t.pnl_r for t in closed])) if closed else 0,
        "total_r": float(np.sum([t.pnl_r for t in closed])) if closed else 0,
        "tp_count": sum(1 for t in closed if t.outcome == "tp"),
        "sl_count": sum(1 for t in closed if t.outcome == "sl"),
        "expiry_count": sum(1 for t in closed if t.outcome == "expiry"),
    }
    of_stats = {"of_confirmed": of_confirmed, "of_rejected": of_rejected}
    return trades, stats, of_stats


def run_comparison(symbols: list[str], test_days: int = 7) -> None:
    """Run backtest WITH and WITHOUT OF gate. Compare.
    """
    print(f"\n{'='*72}\nCOMPARING v6 ZONES-ONLY vs v6 + ORDER FLOW ({test_days} days)\n{'='*72}\n")

    for use_of in [False, True]:
        label = "WITH OF (4-gate)" if use_of else "ZONES ONLY (3-gate)"
        print(f"\n{'-'*72}\n{label}\n{'-'*72}")
        all_stats = []
        all_of_stats = {"of_confirmed": 0, "of_rejected": 0}
        for sym in symbols:
            print(f"  [{sym}] backtesting...")
            try:
                trades, stats, of_stats = _backtest_of_symbol(
                    sym, test_days=test_days, of_days=test_days, use_of_gate=use_of,
                )
            except Exception as e:
                print(f"    FAIL: {e}")
                import traceback
                traceback.print_exc()
                continue
            all_stats.append(stats)
            all_of_stats["of_confirmed"] += of_stats["of_confirmed"]
            all_of_stats["of_rejected"] += of_stats["of_rejected"]
            print(f"    trades: {stats['trades_total']}, WR: {stats['wr']:.1f}%, "
                  f"exp: {stats['expectancy_r']:+.3f}R, total: {stats['total_r']:+.2f}R")

        df = pd.DataFrame(all_stats)
        if len(df) > 0:
            tot_closed = df["trades_closed"].sum()
            tot_wins = df["wins"].sum()
            tot_r = df["total_r"].sum()
            agg_wr = (tot_wins / tot_closed * 100) if tot_closed else 0
            agg_exp = tot_r / tot_closed if tot_closed else 0
            print(f"\n  AGGREGATE:")
            print(f"    Trades closed:    {tot_closed}")
            print(f"    Wins:             {tot_wins}")
            print(f"    WR:               {agg_wr:.1f}%")
            print(f"    Expectancy:       {agg_exp:+.3f}R")
            print(f"    Total R:          {tot_r:+.2f}")
            if use_of:
                print(f"    OF confirmed:     {all_of_stats['of_confirmed']}")
                print(f"    OF rejected:      {all_of_stats['of_rejected']}")
                pct = all_of_stats["of_rejected"] / max(1, all_of_stats["of_confirmed"] + all_of_stats["of_rejected"]) * 100
                print(f"    OF reject rate:   {pct:.1f}%")


if __name__ == "__main__":
    OF_SYMBOLS = ["BTC", "SOL", "AVAX", "ONDO"]
    run_comparison(OF_SYMBOLS, test_days=30)
