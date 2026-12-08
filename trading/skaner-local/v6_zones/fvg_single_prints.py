"""FVG / single-print proxy zones for V6.2.

Crypto does not give us native TPO single prints from the exchange feed here, so
this module uses a practical imbalance proxy:
  - classic three-candle fair value gaps
  - strong directional displacement bars with low overlap
Both are treated as imbalance zones, not as standalone entry permission.
"""
from __future__ import annotations

import pandas as pd


def fvg_zones_at_time(
    df: pd.DataFrame,
    ts: pd.Timestamp,
    lookback: int = 120,
    min_gap_pct: float = 0.0015,
    band_pad_pct: float = 0.0005,
) -> list[dict]:
    df_until = df[df["ts"] <= ts].tail(lookback).reset_index(drop=True)
    if len(df_until) < 3:
        return []

    zones: list[dict] = []
    for i in range(2, len(df_until)):
        left = df_until.iloc[i - 2]
        cur = df_until.iloc[i]

        # Bullish FVG: current low leaves a gap above the high two bars ago.
        if float(cur["low"]) > float(left["high"]):
            bottom = float(left["high"])
            top = float(cur["low"])
            if (top - bottom) / ((top + bottom) / 2) >= min_gap_pct:
                zones.append({
                    "top": top * (1 + band_pad_pct),
                    "bottom": bottom * (1 - band_pad_pct),
                    "source": "fvg_bull",
                    "type": "bull",
                    "strength": 0.75,
                })

        # Bearish FVG: current high leaves a gap below the low two bars ago.
        if float(cur["high"]) < float(left["low"]):
            bottom = float(cur["high"])
            top = float(left["low"])
            if (top - bottom) / ((top + bottom) / 2) >= min_gap_pct:
                zones.append({
                    "top": top * (1 + band_pad_pct),
                    "bottom": bottom * (1 - band_pad_pct),
                    "source": "fvg_bear",
                    "type": "bear",
                    "strength": 0.75,
                })

    return zones[-12:]


def single_print_proxy_zones_at_time(
    df: pd.DataFrame,
    ts: pd.Timestamp,
    lookback: int = 96,
    body_atr_mult: float = 1.4,
    overlap_max_pct: float = 0.35,
) -> list[dict]:
    df_until = df[df["ts"] <= ts].tail(lookback).reset_index(drop=True)
    if len(df_until) < 20:
        return []

    ranges = (df_until["high"] - df_until["low"]).replace(0, pd.NA)
    atr_proxy = ranges.rolling(14).mean()
    zones: list[dict] = []
    for i in range(15, len(df_until)):
        prev = df_until.iloc[i - 1]
        bar = df_until.iloc[i]
        atr = float(atr_proxy.iloc[i])
        if pd.isna(atr) or atr <= 0:
            continue
        body = abs(float(bar["close"]) - float(bar["open"]))
        if body < atr * body_atr_mult:
            continue

        overlap = max(0.0, min(float(prev["high"]), float(bar["high"])) - max(float(prev["low"]), float(bar["low"])))
        overlap_pct = overlap / max(float(bar["high"]) - float(bar["low"]), 1e-9)
        if overlap_pct > overlap_max_pct:
            continue

        if float(bar["close"]) > float(bar["open"]):
            bottom = max(float(prev["high"]), float(bar["low"]))
            top = min(float(bar["close"]), float(bar["high"]))
            z_type = "bull"
            source = "single_print_bull"
        else:
            bottom = max(float(bar["close"]), float(bar["low"]))
            top = min(float(prev["low"]), float(bar["high"]))
            z_type = "bear"
            source = "single_print_bear"

        if top <= bottom:
            continue
        zones.append({
            "top": top,
            "bottom": bottom,
            "source": source,
            "type": z_type,
            "strength": 0.65,
        })

    return zones[-8:]
