"""Order Block detection (SMC).

Bullish OB: last bearish candle before bullish Break of Structure (BOS).
  After BOS, this candle's body acts as SUPPORT — pullback to it = LONG opportunity.

Bearish OB: last bullish candle before bearish BOS.
  After BOS, this candle's body acts as RESISTANCE — pullback to it = SHORT opportunity.

BOS = close beyond prior swing high (bull) or low (bear).

Strength = impulse magnitude (how far price moved beyond swing in N bars after).

Mitigation = zone invalidated when price closes through the body (full mitigation)
  or wicks deeply through it (partial mitigation, weakens but not kills).
"""
from __future__ import annotations

import pandas as pd
import numpy as np


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average True Range."""
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [(high - low), (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    return tr.rolling(period).mean()


def _swing_points(df: pd.DataFrame, lookback: int = 5) -> tuple[pd.Series, pd.Series]:
    """Mark swing highs/lows.

    Returns:
      swing_high: bool series, True at local max (within ±lookback bars)
      swing_low:  bool series, True at local min
    """
    n = len(df)
    high = df["high"].values
    low = df["low"].values

    swing_high = np.zeros(n, dtype=bool)
    swing_low = np.zeros(n, dtype=bool)

    for i in range(lookback, n - lookback):
        window_h = high[i - lookback : i + lookback + 1]
        window_l = low[i - lookback : i + lookback + 1]
        if high[i] == window_h.max():
            swing_high[i] = True
        if low[i] == window_l.min():
            swing_low[i] = True

    return pd.Series(swing_high, index=df.index), pd.Series(swing_low, index=df.index)


def find_order_blocks(
    df: pd.DataFrame,
    swing_lookback: int = 5,
    bos_lookforward: int = 20,
    impulse_min_atr: float = 1.5,
    max_lookback_for_ob: int = 10,
) -> pd.DataFrame:
    """Detect Order Blocks from OHLCV DataFrame.

    Args:
      df: bars with columns ts, open, high, low, close, volume
      swing_lookback: bars to look both sides for swing detection (default 5)
      bos_lookforward: max bars after swing to wait for BOS (default 20)
      impulse_min_atr: BOS impulse must move at least this many ATR (default 1.5)
      max_lookback_for_ob: how many bars before BOS to search for OB candle (default 10)

    Returns DataFrame of OB zones with columns:
      ts_formed, type ('bull'/'bear'), top, bottom, source='order_block',
      strength (0..1), mitigated (bool, computed at end)
    """
    if len(df) < swing_lookback * 2 + bos_lookforward:
        return pd.DataFrame()

    df = df.reset_index(drop=True).copy()
    df["atr"] = _atr(df)
    sw_h, sw_l = _swing_points(df, swing_lookback)

    zones: list[dict] = []

    # ----- BULLISH OB -----
    # For each swing LOW, look for BOS UP in next bars,
    # then OB = last bearish candle between swing low and BOS bar.
    for i in df.index[sw_l]:
        if i + bos_lookforward >= len(df):
            break

        atr_i = df.at[i, "atr"]
        if pd.isna(atr_i) or atr_i == 0:
            continue

        # Find swing high to break (recent before swing low? Or simply look at next swing high)
        # Simplification: BOS = close > recent rolling max (last 10 bars high)
        prior_high = df["high"].iloc[max(0, i - swing_lookback) : i + 1].max()

        bos_idx = None
        for j in range(i + 1, min(i + bos_lookforward + 1, len(df))):
            if df.at[j, "close"] > prior_high + impulse_min_atr * atr_i:
                bos_idx = j
                break

        if bos_idx is None:
            continue

        # Find last BEARISH candle (close<open) in window [bos_idx - max_lookback_for_ob, bos_idx)
        ob_idx = None
        search_start = max(i, bos_idx - max_lookback_for_ob)
        for k in range(bos_idx - 1, search_start - 1, -1):
            if df.at[k, "close"] < df.at[k, "open"]:
                ob_idx = k
                break

        if ob_idx is None:
            continue

        ob_top = df.at[ob_idx, "open"]   # top of bearish body
        ob_bottom = df.at[ob_idx, "low"]  # full wick low for safety
        impulse_pct = (df.at[bos_idx, "close"] - prior_high) / prior_high
        strength = min(1.0, impulse_pct * 50)  # 2% impulse → 1.0

        zones.append({
            "ts_formed": df.at[ob_idx, "ts"],
            "type": "bull",
            "top": ob_top,
            "bottom": ob_bottom,
            "source": "order_block",
            "strength": round(float(strength), 3),
            "mitigated": False,
            "_idx_formed": ob_idx,
        })

    # ----- BEARISH OB -----
    # For each swing HIGH, look for BOS DOWN, then OB = last bullish candle.
    for i in df.index[sw_h]:
        if i + bos_lookforward >= len(df):
            break

        atr_i = df.at[i, "atr"]
        if pd.isna(atr_i) or atr_i == 0:
            continue

        prior_low = df["low"].iloc[max(0, i - swing_lookback) : i + 1].min()

        bos_idx = None
        for j in range(i + 1, min(i + bos_lookforward + 1, len(df))):
            if df.at[j, "close"] < prior_low - impulse_min_atr * atr_i:
                bos_idx = j
                break

        if bos_idx is None:
            continue

        ob_idx = None
        search_start = max(i, bos_idx - max_lookback_for_ob)
        for k in range(bos_idx - 1, search_start - 1, -1):
            if df.at[k, "close"] > df.at[k, "open"]:
                ob_idx = k
                break

        if ob_idx is None:
            continue

        ob_top = df.at[ob_idx, "high"]   # full wick high for safety
        ob_bottom = df.at[ob_idx, "open"]  # bottom of bullish body
        impulse_pct = (prior_low - df.at[bos_idx, "close"]) / prior_low
        strength = min(1.0, impulse_pct * 50)

        zones.append({
            "ts_formed": df.at[ob_idx, "ts"],
            "type": "bear",
            "top": ob_top,
            "bottom": ob_bottom,
            "source": "order_block",
            "strength": round(float(strength), 3),
            "mitigated": False,
            "_idx_formed": ob_idx,
        })

    if not zones:
        return pd.DataFrame()

    out = pd.DataFrame(zones).sort_values("ts_formed").reset_index(drop=True)

    # Compute mitigation: did price close THROUGH the zone after formation?
    for i, z in out.iterrows():
        idx0 = int(z["_idx_formed"]) + 1
        if idx0 >= len(df):
            continue
        forward = df.iloc[idx0:]
        if z["type"] == "bull":
            # Bullish OB mitigated if any close BELOW bottom
            if (forward["close"] < z["bottom"]).any():
                out.at[i, "mitigated"] = True
        else:
            # Bearish OB mitigated if any close ABOVE top
            if (forward["close"] > z["top"]).any():
                out.at[i, "mitigated"] = True

    return out.drop(columns=["_idx_formed"])


if __name__ == "__main__":
    # Quick sanity check on cached BTC 1h data
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from v6_zones.data_fetcher import load_klines

    df = load_klines("BTC", "1h")
    obs = find_order_blocks(df)
    print(f"Found {len(obs)} OB zones on BTC 1h ({len(df)} bars)")
    if len(obs) > 0:
        print("\nLast 5 OBs:")
        print(obs.tail(5).to_string())
        active = obs[~obs["mitigated"]]
        print(f"\nActive (not mitigated): {len(active)} / {len(obs)}")
        print(f"  bull: {(active['type'] == 'bull').sum()}")
        print(f"  bear: {(active['type'] == 'bear').sum()}")
