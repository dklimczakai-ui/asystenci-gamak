"""Anchored VWAP — daily and weekly.

VWAP = cumulative(price × volume) / cumulative(volume), reset on each new period.

Daily VWAP: anchor = 00:00 UTC each day.
Weekly VWAP: anchor = Monday 00:00 UTC each week.

Output: timestamped VWAP value + ±0.3% zone band (treats VWAP as zone, not line).
For confluence scoring zones overlap when price is within VWAP zone.

Plus standard deviation bands (1sd, 2sd) — strong dynamic S/R.
"""
from __future__ import annotations

import pandas as pd
import numpy as np


def _typical_price(df: pd.DataFrame) -> pd.Series:
    return (df["high"] + df["low"] + df["close"]) / 3.0


def _vwap_series(df: pd.DataFrame, anchor: pd.Series) -> pd.Series:
    """Compute VWAP per anchor group, returning per-row VWAP."""
    tp = _typical_price(df)
    vol = df["volume"]

    # cumulative within each anchor group
    df_local = pd.DataFrame({"tp": tp, "vol": vol, "anchor": anchor})
    df_local["cum_pv"] = df_local.groupby("anchor")["tp"].transform(
        lambda x: (x * df_local.loc[x.index, "vol"]).cumsum()
    )
    df_local["cum_v"] = df_local.groupby("anchor")["vol"].cumsum()
    return df_local["cum_pv"] / df_local["cum_v"].replace(0, np.nan)


def _vwap_std_bands(df: pd.DataFrame, vwap: pd.Series, anchor: pd.Series, n_sigma: float) -> tuple[pd.Series, pd.Series]:
    """Compute VWAP ± n_sigma std deviation bands.

    Std is computed per anchor group on (typical_price - vwap) volume-weighted.
    """
    tp = _typical_price(df)
    diff_sq = (tp - vwap) ** 2
    df_local = pd.DataFrame({
        "diff_sq": diff_sq,
        "vol": df["volume"],
        "anchor": anchor,
    })
    df_local["cum_dv"] = df_local.groupby("anchor")["diff_sq"].transform(
        lambda x: (x * df_local.loc[x.index, "vol"]).cumsum()
    )
    df_local["cum_v"] = df_local.groupby("anchor")["vol"].cumsum()
    var = df_local["cum_dv"] / df_local["cum_v"].replace(0, np.nan)
    std = np.sqrt(var.fillna(0))
    return vwap + n_sigma * std, vwap - n_sigma * std


def compute_anchored_vwap(df: pd.DataFrame, anchor: str = "daily") -> pd.DataFrame:
    """Compute anchored VWAP with std bands.

    Args:
      df: OHLCV with 'ts' column (UTC datetime)
      anchor: 'daily' or 'weekly'

    Returns df with new columns:
      vwap, vwap_upper_1, vwap_lower_1, vwap_upper_2, vwap_lower_2
    """
    df = df.copy().reset_index(drop=True)
    if anchor == "daily":
        anchor_series = df["ts"].dt.floor("D")
    elif anchor == "weekly":
        # Anchor to Monday 00:00 UTC
        anchor_series = (df["ts"] - pd.to_timedelta(df["ts"].dt.dayofweek, unit="D")).dt.floor("D")
    else:
        raise ValueError(f"Unknown anchor: {anchor}")

    vwap = _vwap_series(df, anchor_series)
    upper1, lower1 = _vwap_std_bands(df, vwap, anchor_series, 1.0)
    upper2, lower2 = _vwap_std_bands(df, vwap, anchor_series, 2.0)

    return df.assign(
        vwap=vwap,
        vwap_upper_1=upper1,
        vwap_lower_1=lower1,
        vwap_upper_2=upper2,
        vwap_lower_2=lower2,
    )


def vwap_zones_at_time(
    df_with_vwap: pd.DataFrame,
    ts: pd.Timestamp,
    band_pct: float = 0.003,
) -> list[dict]:
    """Return list of VWAP-based zones active at given timestamp.

    Each zone is treated as a band: VWAP ± band_pct (default 0.3%).
    Plus sd bands as separate zones.

    Returns list of dicts: {top, bottom, source, type, strength}.
    """
    row = df_with_vwap[df_with_vwap["ts"] <= ts]
    if len(row) == 0:
        return []
    last = row.iloc[-1]

    zones: list[dict] = []
    if not pd.isna(last.get("vwap")):
        v = float(last["vwap"])
        zones.append({
            "top": v * (1 + band_pct),
            "bottom": v * (1 - band_pct),
            "source": "vwap_d",
            "type": "neutral",  # acts as both S/R depending on direction
            "strength": 0.7,    # daily VWAP strong dynamic level
        })
    for src, col, strength in [
        ("vwap_d_lower_1", "vwap_lower_1", 0.5),
        ("vwap_d_upper_1", "vwap_upper_1", 0.5),
        ("vwap_d_lower_2", "vwap_lower_2", 0.6),
        ("vwap_d_upper_2", "vwap_upper_2", 0.6),
    ]:
        if pd.isna(last.get(col)):
            continue
        v = float(last[col])
        zones.append({
            "top": v * (1 + band_pct),
            "bottom": v * (1 - band_pct),
            "source": src,
            "type": "bull" if "lower" in col else "bear",
            "strength": strength,
        })
    return zones


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from v6_zones.data_fetcher import load_klines

    df = load_klines("BTC", "1h")
    df_d = compute_anchored_vwap(df, "daily")
    df_w = compute_anchored_vwap(df_d, "weekly")  # chain — actually need separate for weekly
    df_w = compute_anchored_vwap(df, "weekly")

    last = df_d.iloc[-1]
    print(f"BTC 1h, last bar: {last['ts']} close={last['close']:.1f}")
    print(f"  Daily VWAP:  {last['vwap']:.1f}")
    print(f"    +1sd:       {last['vwap_upper_1']:.1f}")
    print(f"    -1sd:       {last['vwap_lower_1']:.1f}")
    print(f"    +2sd:       {last['vwap_upper_2']:.1f}")
    print(f"    -2sd:       {last['vwap_lower_2']:.1f}")

    last_w = df_w.iloc[-1]
    print(f"\n  Weekly VWAP: {last_w['vwap']:.1f}")
    print(f"    +1sd:       {last_w['vwap_upper_1']:.1f}")
    print(f"    -1sd:       {last_w['vwap_lower_1']:.1f}")

    print("\n  Zones at last timestamp (daily):")
    zones = vwap_zones_at_time(df_d, last["ts"])
    for z in zones:
        print(f"    {z['source']:18s} {z['bottom']:.1f} - {z['top']:.1f}  strength={z['strength']}")
