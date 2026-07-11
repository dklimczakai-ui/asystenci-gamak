"""HTF Key Levels — Daily and Weekly highs/lows.

Strong structural S/R levels:
  - Previous Day High (PDH) / Previous Day Low (PDL)
  - Previous Week High (PWH) / Previous Week Low (PWL)
  - Current Day Open
  - Current Week Open
  - Round numbers (psychological levels)

These act as magnets and reaction zones. Especially powerful when confluence with other tools.

Usage: at any timestamp t, get list of HTF zones currently active.
Each level is treated as a band ±0.15% (tighter than VWAP since these are EXACT levels).
"""
from __future__ import annotations

import pandas as pd
import numpy as np


def htf_levels_at_time(
    df_1h: pd.DataFrame,
    df_1d: pd.DataFrame,
    ts: pd.Timestamp,
    band_pct: float = 0.0015,
    include_round: bool = True,
    round_step_pct: float = 0.01,  # for round numbers, e.g. 1% steps
) -> list[dict]:
    """Return HTF zones active at time `ts`.

    Args:
      df_1h: 1h klines for current price context
      df_1d: 1d klines for daily/weekly levels
      ts: current timestamp
      band_pct: zone half-width as fraction of price
      include_round: also include nearest round numbers
      round_step_pct: spacing for round number search

    Returns list of dicts with keys: top, bottom, source, type, strength
    """
    if len(df_1d) < 2:
        return []

    # Find current and previous day in 1d data
    today = pd.Timestamp(ts).floor("D")
    df_d_past = df_1d[df_1d["ts"] < today]
    if len(df_d_past) < 2:
        return []

    prev_day = df_d_past.iloc[-1]
    prev_2_days = df_d_past.iloc[-2]

    zones: list[dict] = []

    def _add_level(price: float, source: str, level_type: str, strength: float):
        zones.append({
            "top": price * (1 + band_pct),
            "bottom": price * (1 - band_pct),
            "source": source,
            "type": level_type,
            "strength": strength,
        })

    # PDH / PDL — strongest daily reference
    _add_level(prev_day["high"], "PDH", "bear", 0.8)  # PDH usually resistance
    _add_level(prev_day["low"], "PDL", "bull", 0.8)   # PDL usually support

    # 2 days ago (still relevant)
    _add_level(prev_2_days["high"], "PDH-1", "bear", 0.5)
    _add_level(prev_2_days["low"], "PDH-1", "bull", 0.5)

    # Current day OPEN — pivot for the session
    today_bars = df_1d[df_1d["ts"] >= today]
    if len(today_bars) > 0:
        today_open = today_bars.iloc[0]["open"]
        _add_level(today_open, "DOpen", "neutral", 0.6)

    # Weekly levels — start of current week (Monday) and previous week
    week_anchor = today - pd.to_timedelta(today.dayofweek, unit="D")
    prev_week_anchor = week_anchor - pd.Timedelta(days=7)
    prev_week_bars = df_1d[(df_1d["ts"] >= prev_week_anchor) & (df_1d["ts"] < week_anchor)]
    if len(prev_week_bars) > 0:
        pwh = prev_week_bars["high"].max()
        pwl = prev_week_bars["low"].min()
        _add_level(pwh, "PWH", "bear", 0.9)  # weekly = very strong
        _add_level(pwl, "PWL", "bull", 0.9)

    current_week_bars = df_1d[df_1d["ts"] >= week_anchor]
    if len(current_week_bars) > 0:
        wopen = current_week_bars.iloc[0]["open"]
        _add_level(wopen, "WOpen", "neutral", 0.7)

    # Round numbers near current price
    if include_round:
        # Find current price from 1h
        recent_1h = df_1h[df_1h["ts"] <= ts]
        if len(recent_1h) > 0:
            cur_price = recent_1h.iloc[-1]["close"]
            # Find round numbers within ±5% range
            search_range = cur_price * 0.05
            # For BTC ~$80k → $1000 steps; for ONDO ~$0.30 → $0.01 steps
            # Auto-scale: round to ~1% step
            magnitude = 10 ** (int(np.log10(cur_price * round_step_pct)))
            # Generate round levels around current price
            base = round(cur_price / magnitude) * magnitude
            for offset in [-3, -2, -1, 0, 1, 2, 3]:
                level = base + offset * magnitude
                if abs(level - cur_price) / cur_price < 0.05 and level > 0:
                    _add_level(level, "round", "neutral", 0.4)

    return zones


def all_htf_levels_history(
    df_1h: pd.DataFrame,
    df_1d: pd.DataFrame,
) -> pd.DataFrame:
    """Compute HTF levels for every 1h bar in df_1h. Useful for backtest.

    Returns DataFrame indexed by ts with HTF level values as columns.
    Heavy compute — can be slow for large timeframes.
    """
    rows: list[dict] = []
    df_1h_sorted = df_1h.sort_values("ts").reset_index(drop=True)

    last_day = None
    cached_zones: list[dict] = []

    for _, bar in df_1h_sorted.iterrows():
        ts = bar["ts"]
        cur_day = ts.floor("D")
        # Only recompute when day changes (HTF levels static within day, except round numbers)
        if cur_day != last_day:
            cached_zones = htf_levels_at_time(df_1h_sorted, df_1d, ts, include_round=False)
            last_day = cur_day
        # round numbers depend on price — recompute per bar
        round_zones = htf_levels_at_time(
            df_1h_sorted.iloc[: len(df_1h_sorted)], df_1d, ts, include_round=True
        )
        round_only = [z for z in round_zones if z["source"] == "round"]
        zones_now = cached_zones + round_only
        for z in zones_now:
            rows.append({"ts": ts, **z})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from v6_zones.data_fetcher import load_klines

    df_1h = load_klines("BTC", "1h")
    df_1d = load_klines("BTC", "1d")

    last_ts = df_1h.iloc[-1]["ts"]
    last_close = df_1h.iloc[-1]["close"]
    print(f"BTC at {last_ts}, close=${last_close:,.1f}")
    print(f"\nHTF zones active now:")

    zones = htf_levels_at_time(df_1h, df_1d, last_ts)
    for z in sorted(zones, key=lambda x: x["bottom"]):
        center = (z["top"] + z["bottom"]) / 2
        dist_pct = (center - last_close) / last_close * 100
        print(f"  {z['source']:7s} ${z['bottom']:>9,.1f} - ${z['top']:>9,.1f}  ({z['type']:8s} str={z['strength']})  {dist_pct:+.2f}% from current")
