"""Entry trigger patterns — confirmation when price hits zone.

Detects price-action signals indicating reversal/continuation at zones:
  1. Pin bar (rejection wick)
  2. Bullish/bearish engulfing
  3. Liquidity sweep + close back inside

These are bar-level patterns operating on klines (no orderflow needed).
Used as Gate 3 in 4-gate filter.
"""
from __future__ import annotations

import pandas as pd
import numpy as np


def detect_pin_bar(bar: pd.Series, prev_bar: pd.Series, atr: float, body_max_pct: float = 0.35) -> str | None:
    """Detect pin bar (rejection wick).

    Bullish pin: long lower wick, small body, close in upper third.
    Bearish pin: long upper wick, small body, close in lower third.

    Args:
      bar: current bar (open, high, low, close)
      prev_bar: previous bar for context
      atr: current ATR
      body_max_pct: body must be < this fraction of total range

    Returns 'bull' / 'bear' / None
    """
    o, h, l, c = bar["open"], bar["high"], bar["low"], bar["close"]
    total_range = h - l
    if total_range <= 0:
        return None
    body = abs(c - o)
    body_pct = body / total_range

    if body_pct > body_max_pct:
        return None
    # body must be at least 0.3 ATR for noise filter
    if total_range < atr * 0.5:
        return None

    upper_wick = h - max(o, c)
    lower_wick = min(o, c) - l

    if lower_wick > 2 * upper_wick and lower_wick > 0.5 * total_range:
        # Bullish pin (rejection of lower prices)
        # close should be in upper part of range
        if c > l + 0.6 * total_range:
            return "bull"
    if upper_wick > 2 * lower_wick and upper_wick > 0.5 * total_range:
        # Bearish pin
        if c < h - 0.6 * total_range:
            return "bear"
    return None


def detect_engulfing(bar: pd.Series, prev_bar: pd.Series, atr: float) -> str | None:
    """Detect engulfing pattern.

    Bullish engulfing: prev bear bar fully engulfed by current bull bar (close > prev open, open <= prev close).
    Bearish engulfing: prev bull bar fully engulfed by current bear bar.

    Returns 'bull' / 'bear' / None
    """
    o, h, l, c = bar["open"], bar["high"], bar["low"], bar["close"]
    po, pc = prev_bar["open"], prev_bar["close"]
    cur_body = abs(c - o)
    prev_body = abs(pc - po)
    if cur_body < atr * 0.7:
        return None  # too small to be meaningful

    if c > o and pc < po:  # current bull, prev bear
        if c >= po and o <= pc:
            return "bull"
    if c < o and pc > po:  # current bear, prev bull
        if c <= po and o >= pc:
            return "bear"
    return None


def detect_liquidity_sweep(
    bar: pd.Series,
    prev_bar: pd.Series,
    recent_high: float,
    recent_low: float,
    atr: float,
) -> str | None:
    """Liquidity sweep + close back inside.

    Bullish sweep: bar.low pierces recent_low (stop run), but close back above recent_low.
      Indicates that retail stops were hit and now reversal can begin.
    Bearish sweep: bar.high pierces recent_high, close back below.

    Args:
      recent_high/low: lookback structure level (typically last 10-20 bar swing)
    """
    h, l, c = bar["high"], bar["low"], bar["close"]
    if recent_low > 0 and l < recent_low * (1 - 0.001):  # pierced
        if c > recent_low:  # closed back inside
            # Wick magnitude meaningful?
            wick = recent_low - l
            if wick > 0.3 * atr:
                return "bull"
    if recent_high > 0 and h > recent_high * (1 + 0.001):
        if c < recent_high:
            wick = h - recent_high
            if wick > 0.3 * atr:
                return "bear"
    return None


def find_trigger(
    df: pd.DataFrame,
    idx: int,
    atr_series: pd.Series,
    sweep_lookback: int = 10,
) -> str | None:
    """Find any trigger at bar idx. Returns 'bull' / 'bear' / None.

    Returns first match priority: pin bar > engulfing > sweep.
    """
    if idx < 1:
        return None
    bar = df.iloc[idx]
    prev = df.iloc[idx - 1]
    atr = float(atr_series.iloc[idx]) if idx < len(atr_series) else 0
    if atr <= 0 or pd.isna(atr):
        return None

    # Pin bar
    pin = detect_pin_bar(bar, prev, atr)
    if pin:
        return pin

    # Engulfing
    eng = detect_engulfing(bar, prev, atr)
    if eng:
        return eng

    # Sweep needs recent structure
    if idx >= sweep_lookback:
        recent = df.iloc[max(0, idx - sweep_lookback) : idx]
        rh = recent["high"].max()
        rl = recent["low"].min()
        sw = detect_liquidity_sweep(bar, prev, rh, rl, atr)
        if sw:
            return sw

    return None


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent.parent))
    from v6_zones.data_fetcher import load_klines
    from v6_zones.zones.order_blocks import _atr

    df = load_klines("BTC", "1h")
    atr = _atr(df)

    triggers = []
    for i in range(1, len(df)):
        t = find_trigger(df, i, atr)
        if t:
            triggers.append({
                "ts": df.iloc[i]["ts"],
                "type": t,
                "close": df.iloc[i]["close"],
            })

    df_t = pd.DataFrame(triggers)
    print(f"BTC 1h ({len(df)} bars): {len(triggers)} triggers detected")
    print(f"  bull: {(df_t['type'] == 'bull').sum()}")
    print(f"  bear: {(df_t['type'] == 'bear').sum()}")
    print("\nLast 10 triggers:")
    print(df_t.tail(10).to_string())
