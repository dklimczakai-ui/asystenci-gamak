"""v6.0 Backtest engine.

Sequential bar-by-bar simulation:
  For each 1h bar in test period:
    1. Compute active zones at this timestamp (from cached HTF + OB + VWAP)
    2. Detect trigger pattern on current bar
    3. If trigger + price in HIGH-confluence zone → simulate entry
    4. Track: SL hit, TP hit, expiry, partial fill

Trade logic:
  Entry: trigger bar close
  SL: opposite zone boundary + 0.3 * ATR buffer
  TP: nearest opposite confluence zone (or min RR 2.0 fallback)
  Direction: matches confluence zone type AND trigger type

Baseline comparison (v5.0):
  Same data, but PULLBACK_EMA20 logic from v5.0 codebase.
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
class Trade:
    symbol: str
    direction: str          # 'LONG' / 'SHORT'
    entry_ts: pd.Timestamp
    entry_price: float
    sl: float
    tp: float
    confluence_score: float
    n_tools: int
    sources: str
    exit_ts: pd.Timestamp | None = None
    exit_price: float | None = None
    outcome: str = "open"   # 'tp' / 'sl' / 'expiry'
    bars_held: int = 0
    pnl_r: float = 0.0      # PnL in R units (1R = risk)


def _backtest_v6_symbol(
    symbol: str,
    test_days: int = 30,
    min_confluence_score: float = 1.5,
    min_unique_tools: int = 2,
    min_rr: float = 2.0,
    max_hold_bars: int = 48,  # 48h hold max
    in_zone_proximity: float = 0.003,  # 0.3% proximity to zone center
) -> tuple[list[Trade], dict]:
    """Run backtest for one symbol.

    Returns (trades, stats dict).
    """
    df_1h = load_klines(symbol, "1h").sort_values("ts").reset_index(drop=True)
    df_1d = load_klines(symbol, "1d").sort_values("ts").reset_index(drop=True)

    # Use only last test_days of 1h for entries (rest for context)
    test_start_ts = df_1h.iloc[-1]["ts"] - pd.Timedelta(days=test_days)
    test_idx_start = df_1h[df_1h["ts"] >= test_start_ts].index.min()
    if pd.isna(test_idx_start):
        return [], {}

    # Precompute heavy
    ob_zones = find_order_blocks(df_1h)
    vwap_d_df = compute_anchored_vwap(df_1h, "daily")
    vwap_w_df = compute_anchored_vwap(df_1h, "weekly")
    atr_series = _atr(df_1h)

    trades: list[Trade] = []
    open_trades: list[Trade] = []

    for i in range(int(test_idx_start), len(df_1h)):
        bar = df_1h.iloc[i]
        ts = bar["ts"]
        close = bar["close"]
        atr = atr_series.iloc[i] if i < len(atr_series) else 0
        if pd.isna(atr) or atr <= 0:
            continue

        # ---- Update open trades ----
        next_open: list[Trade] = []
        for t in open_trades:
            t.bars_held += 1
            high, low = bar["high"], bar["low"]
            if t.direction == "LONG":
                if low <= t.sl:
                    t.exit_ts = ts
                    t.exit_price = t.sl
                    t.outcome = "sl"
                    t.pnl_r = -1.0
                    trades.append(t)
                    continue
                if high >= t.tp:
                    t.exit_ts = ts
                    t.exit_price = t.tp
                    t.outcome = "tp"
                    t.pnl_r = (t.tp - t.entry_price) / (t.entry_price - t.sl)
                    trades.append(t)
                    continue
            else:  # SHORT
                if high >= t.sl:
                    t.exit_ts = ts
                    t.exit_price = t.sl
                    t.outcome = "sl"
                    t.pnl_r = -1.0
                    trades.append(t)
                    continue
                if low <= t.tp:
                    t.exit_ts = ts
                    t.exit_price = t.tp
                    t.outcome = "tp"
                    t.pnl_r = (t.entry_price - t.tp) / (t.sl - t.entry_price)
                    trades.append(t)
                    continue
            if t.bars_held >= max_hold_bars:
                t.exit_ts = ts
                t.exit_price = close
                t.outcome = "expiry"
                if t.direction == "LONG":
                    t.pnl_r = (close - t.entry_price) / (t.entry_price - t.sl)
                else:
                    t.pnl_r = (t.entry_price - close) / (t.sl - t.entry_price)
                trades.append(t)
                continue
            next_open.append(t)
        open_trades = next_open

        # ---- Don't open new trades if already at max ----
        if len(open_trades) >= 5:
            continue

        # ---- Detect trigger on this bar ----
        trigger = find_trigger(df_1h, i, atr_series)
        if trigger is None:
            continue

        # ---- Collect active zones ----
        zones: list[dict] = []
        ob_active = ob_zones[
            (ob_zones["ts_formed"] <= ts) & (~ob_zones["mitigated"])
        ]
        for _, ob in ob_active.iterrows():
            zones.append({
                "top": ob["top"], "bottom": ob["bottom"],
                "source": ob["source"], "type": ob["type"], "strength": ob["strength"],
            })
        zones.extend(vwap_zones_at_time(vwap_d_df, ts))
        wkly = vwap_zones_at_time(vwap_w_df, ts)
        for z in wkly:
            z["source"] = z["source"].replace("vwap_d", "vwap_w")
        zones.extend(wkly)
        zones.extend(htf_levels_at_time(df_1h, df_1d, ts))
        zones.extend(fibo_zones_at_time(df_1h, ts))
        zones.extend(vp_zones_at_time(df_1h, ts))

        confluence = score_confluence(
            zones, ref_price=close,
            min_score=min_confluence_score, min_unique_tools=min_unique_tools,
        )
        if not confluence:
            continue

        # Find zone matching direction & price proximity
        # For LONG entry, need price IN bull zone (price near zone bottom = bouncing)
        # For SHORT entry, need price IN bear zone
        matched_zone = None
        for cz in confluence:
            zone_center = cz.center
            dist_pct = abs(close - zone_center) / close
            if dist_pct > in_zone_proximity * 3:  # 0.9% — outer rejection band
                continue

            # Direction matching
            if trigger == "bull" and cz.type in ("bull", "neutral"):
                # LONG entry only if price is at/below zone center (bouncing UP from support)
                if close <= cz.top * 1.001:
                    matched_zone = cz
                    break
            if trigger == "bear" and cz.type in ("bear", "neutral"):
                if close >= cz.bottom * 0.999:
                    matched_zone = cz
                    break

        if matched_zone is None:
            continue

        # ---- Build trade ----
        sl_buffer = atr * 0.5
        if trigger == "bull":
            direction = "LONG"
            entry = close
            sl = matched_zone.bottom - sl_buffer
            risk = entry - sl
            if risk <= 0:
                continue
            # TP = nearest opposite-type confluence zone above
            tp_candidates = [c for c in confluence if c.type in ("bear", "neutral") and c.center > entry]
            if tp_candidates:
                tp = tp_candidates[0].bottom  # take just below resistance
            else:
                tp = entry + risk * min_rr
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
            if tp_candidates:
                tp = tp_candidates[0].top
            else:
                tp = entry - risk * min_rr
            if (entry - tp) / risk < min_rr:
                continue

        trade = Trade(
            symbol=symbol,
            direction=direction,
            entry_ts=ts,
            entry_price=entry,
            sl=sl,
            tp=tp,
            confluence_score=matched_zone.score,
            n_tools=matched_zone.n_tools,
            sources=",".join(matched_zone.sources),
        )
        open_trades.append(trade)

    # Force close remaining open trades at last bar
    last_bar = df_1h.iloc[-1]
    for t in open_trades:
        t.exit_ts = last_bar["ts"]
        t.exit_price = last_bar["close"]
        t.outcome = "open_at_end"
        if t.direction == "LONG":
            t.pnl_r = (t.exit_price - t.entry_price) / (t.entry_price - t.sl)
        else:
            t.pnl_r = (t.entry_price - t.exit_price) / (t.sl - t.entry_price)
        trades.append(t)

    # Stats
    closed = [t for t in trades if t.outcome in ("tp", "sl", "expiry")]
    wins = [t for t in closed if t.pnl_r > 0]
    losses = [t for t in closed if t.pnl_r <= 0]
    stats = {
        "symbol": symbol,
        "trades_total": len(trades),
        "trades_closed": len(closed),
        "wins": len(wins),
        "losses": len(losses),
        "wr": (len(wins) / len(closed) * 100) if closed else 0,
        "avg_win_r": float(np.mean([t.pnl_r for t in wins])) if wins else 0,
        "avg_loss_r": float(np.mean([t.pnl_r for t in losses])) if losses else 0,
        "expectancy_r": float(np.mean([t.pnl_r for t in closed])) if closed else 0,
        "total_r": float(np.sum([t.pnl_r for t in closed])) if closed else 0,
        "tp_count": sum(1 for t in closed if t.outcome == "tp"),
        "sl_count": sum(1 for t in closed if t.outcome == "sl"),
        "expiry_count": sum(1 for t in closed if t.outcome == "expiry"),
    }
    return trades, stats


def run_full_backtest(symbols: list[str], test_days: int = 30) -> pd.DataFrame:
    all_trades: list[Trade] = []
    all_stats: list[dict] = []
    for sym in symbols:
        print(f"\n[{sym}] backtesting v6.0 last {test_days}d...")
        try:
            trades, stats = _backtest_v6_symbol(sym, test_days=test_days)
        except Exception as e:
            print(f"  FAIL: {e}")
            continue
        all_trades.extend(trades)
        all_stats.append(stats)
        print(f"  trades: {stats['trades_total']}, WR: {stats['wr']:.1f}%, "
              f"expectancy: {stats['expectancy_r']:+.3f}R, total: {stats['total_r']:+.2f}R")

    print("\n" + "=" * 70)
    print("AGGREGATE v6.0:")
    df_stats = pd.DataFrame(all_stats)
    if len(df_stats) > 0:
        total_trades = df_stats["trades_closed"].sum()
        total_r = df_stats["total_r"].sum()
        total_wins = df_stats["wins"].sum()
        agg_wr = (total_wins / total_trades * 100) if total_trades else 0
        agg_exp = total_r / total_trades if total_trades else 0
        print(f"  Symbols backtested:  {len(df_stats)}")
        print(f"  Total trades:        {total_trades}")
        print(f"  Total wins:          {total_wins}")
        print(f"  Aggregate WR:        {agg_wr:.1f}%")
        print(f"  Aggregate expect:    {agg_exp:+.3f}R")
        print(f"  Total R:             {total_r:+.2f}")
        print(f"  TP/SL/Expiry:        "
              f"{df_stats['tp_count'].sum()}/{df_stats['sl_count'].sum()}/{df_stats['expiry_count'].sum()}")

    return df_stats


if __name__ == "__main__":
    from v6_zones import SYMBOLS
    df = run_full_backtest(SYMBOLS, test_days=30)
    print("\nPer-symbol summary:")
    print(df[["symbol", "trades_closed", "wr", "expectancy_r", "total_r"]].to_string())
