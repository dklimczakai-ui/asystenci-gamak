"""Fibonacci zones — retracement + extension.

Algorithm:
  1. Find recent significant swing (high → low → high or low → high → low pattern)
  2. Calculate retracement levels (0.382, 0.5, 0.618, 0.786) from swing range
  3. Calculate extension levels (1.272, 1.618) for TP targets
  4. Each level becomes a zone with ±0.2% band
  5. Golden zone (0.5-0.618) gets highest strength (0.8), outer levels (0.382, 0.786) lower (0.5)

Type assignment:
  - For UPTREND swing (low → high): retracements = BULL support, extensions = BEAR resistance/target
  - For DOWNTREND swing: retracements = BEAR resistance, extensions = BULL support/target

Mitigation: Fibo zone invalidated when price closes through it with strong move (1.5×ATR).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Standard Fibonacci levels with their strength weights
RETRACEMENT_LEVELS = {
    0.236: 0.4,
    0.382: 0.55,
    0.500: 0.7,
    0.618: 0.85,   # golden zone
    0.786: 0.65,
}
EXTENSION_LEVELS = {
    1.272: 0.5,
    1.618: 0.7,
    2.000: 0.5,
}


def _find_recent_swing(
    df: pd.DataFrame,
    lookback: int = 80,
    min_swing_pct: float = 0.025,
) -> dict | None:
    """Find most recent significant swing.

    Returns dict with keys: low_idx, high_idx, low_price, high_price, direction
    direction: 'up' = low → high (bullish swing), 'down' = high → low

    Algorithm: in last `lookback` bars find absolute high and absolute low.
    Direction = whichever is most recent. Skip if range < min_swing_pct.
    """
    if len(df) < lookback:
        return None

    recent = df.iloc[-lookback:].reset_index(drop=True)
    high_idx_local = recent["high"].idxmax()
    low_idx_local = recent["low"].idxmin()
    high_price = recent.at[high_idx_local, "high"]
    low_price = recent.at[low_idx_local, "low"]
    swing_pct = (high_price - low_price) / low_price
    if swing_pct < min_swing_pct:
        return None

    # Map local idx back to df idx
    high_idx = len(df) - lookback + high_idx_local
    low_idx = len(df) - lookback + low_idx_local

    if high_idx > low_idx:
        # Low came first, then high → uptrend swing
        direction = "up"
    else:
        direction = "down"

    return {
        "low_idx": low_idx,
        "high_idx": high_idx,
        "low_price": float(low_price),
        "high_price": float(high_price),
        "direction": direction,
        "low_ts": df.iloc[low_idx]["ts"],
        "high_ts": df.iloc[high_idx]["ts"],
    }


def find_fibo_zones(
    df: pd.DataFrame,
    lookback: int = 80,
    band_pct: float = 0.002,
    min_swing_pct: float = 0.025,
) -> pd.DataFrame:
    """Detect Fibonacci zones from recent swing.

    Returns DataFrame of zones (top, bottom, source, type, strength, mitigated).
    Each call returns CURRENT state of zones (no historic — fibos are dynamic).

    For backtest, call this iteratively per bar (using only data up to that bar).
    """
    swing = _find_recent_swing(df, lookback=lookback, min_swing_pct=min_swing_pct)
    if swing is None:
        return pd.DataFrame()

    zones: list[dict] = []
    swing_range = swing["high_price"] - swing["low_price"]
    last_close = df.iloc[-1]["close"]

    if swing["direction"] == "up":
        # Uptrend swing: retracements (down from high) = BULL support
        # extensions (up from high) = BEAR resistance / TP for longs
        for level, strength in RETRACEMENT_LEVELS.items():
            price = swing["high_price"] - level * swing_range
            zones.append({
                "ts_formed": swing["high_ts"],
                "type": "bull",
                "top": price * (1 + band_pct),
                "bottom": price * (1 - band_pct),
                "source": f"fibo_r_{int(level * 1000)}",
                "strength": strength,
                "mitigated": False,
            })
        for level, strength in EXTENSION_LEVELS.items():
            price = swing["low_price"] + level * swing_range
            zones.append({
                "ts_formed": swing["high_ts"],
                "type": "bear",
                "top": price * (1 + band_pct),
                "bottom": price * (1 - band_pct),
                "source": f"fibo_e_{int(level * 1000)}",
                "strength": strength,
                "mitigated": False,
            })
    else:
        # Downtrend swing: retracements (up from low) = BEAR resistance
        # extensions (down from low) = BULL support / TP for shorts
        for level, strength in RETRACEMENT_LEVELS.items():
            price = swing["low_price"] + level * swing_range
            zones.append({
                "ts_formed": swing["low_ts"],
                "type": "bear",
                "top": price * (1 + band_pct),
                "bottom": price * (1 - band_pct),
                "source": f"fibo_r_{int(level * 1000)}",
                "strength": strength,
                "mitigated": False,
            })
        for level, strength in EXTENSION_LEVELS.items():
            price = swing["high_price"] - level * swing_range
            zones.append({
                "ts_formed": swing["low_ts"],
                "type": "bull",
                "top": price * (1 + band_pct),
                "bottom": price * (1 - band_pct),
                "source": f"fibo_e_{int(level * 1000)}",
                "strength": strength,
                "mitigated": False,
            })

    out = pd.DataFrame(zones)
    # Filter zones way too far from current price (>10%)
    out["distance_pct"] = (((out["top"] + out["bottom"]) / 2) - last_close).abs() / last_close
    out = out[out["distance_pct"] <= 0.10].drop(columns=["distance_pct"]).reset_index(drop=True)
    return out


def fibo_zones_at_time(
    df: pd.DataFrame,
    ts: pd.Timestamp,
    lookback: int = 80,
    band_pct: float = 0.002,
) -> list[dict]:
    """Backtest helper: get fibo zones using only data up to ts."""
    df_until = df[df["ts"] <= ts]
    if len(df_until) < lookback:
        return []
    zones_df = find_fibo_zones(df_until, lookback=lookback, band_pct=band_pct)
    if len(zones_df) == 0:
        return []
    return zones_df.to_dict("records")


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from v6_zones.data_fetcher import load_klines

    df = load_klines("BTC", "1h")
    swing = _find_recent_swing(df)
    if swing:
        print(f"BTC recent swing:")
        print(f"  direction: {swing['direction']}")
        print(f"  low: ${swing['low_price']:,.1f} at {swing['low_ts']}")
        print(f"  high: ${swing['high_price']:,.1f} at {swing['high_ts']}")
        print(f"  range: {(swing['high_price'] - swing['low_price']) / swing['low_price'] * 100:.2f}%")

    zones = find_fibo_zones(df)
    print(f"\nFibo zones: {len(zones)}")
    last_close = df.iloc[-1]["close"]
    for _, z in zones.iterrows():
        center = (z["top"] + z["bottom"]) / 2
        dist = (center - last_close) / last_close * 100
        print(f"  {z['source']:14s} {z['type']:5s} ${z['bottom']:>9,.1f}-${z['top']:>9,.1f}  str={z['strength']:.2f}  ({dist:+.2f}%)")
