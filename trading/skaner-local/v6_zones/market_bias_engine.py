"""Market bias engine for V6.2.

This module decides what the market is trying to do before the strategy looks
at a local trigger. A local LONG in a falling auction is not the same setup as a
LONG after buyers reclaim value.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd


@dataclass
class MarketBias:
    direction: str
    regime: str
    trend_1d: str
    trend_1h: str
    value_state: str
    location: str
    long_mode: str
    short_mode: str
    reason: str

    def to_dict(self) -> dict:
        return asdict(self)


def _ema_slope_state(series: pd.Series, span: int) -> str:
    if len(series) < span + 8:
        return "unknown"
    ema = series.ewm(span=span, adjust=False).mean()
    now = float(ema.iloc[-1])
    prev = float(ema.iloc[-6])
    if prev <= 0:
        return "unknown"
    delta = (now - prev) / prev
    if delta > 0.003:
        return "up"
    if delta < -0.003:
        return "down"
    return "flat"


def _price_vs_ema(series: pd.Series, span: int) -> str:
    if len(series) < span + 2:
        return "unknown"
    ema = series.ewm(span=span, adjust=False).mean()
    price = float(series.iloc[-1])
    level = float(ema.iloc[-1])
    if price > level * 1.005:
        return "above"
    if price < level * 0.995:
        return "below"
    return "at"


def _trend(close: pd.Series, span: int) -> str:
    slope = _ema_slope_state(close, span)
    location = _price_vs_ema(close, span)
    if slope == "up" and location in ("above", "at"):
        return "up"
    if slope == "down" and location in ("below", "at"):
        return "down"
    if slope == "flat":
        return "flat"
    return "transition"


def build_market_bias(df_1h: pd.DataFrame, df_1d: pd.DataFrame, context) -> MarketBias:
    close_1h = df_1h["close"].astype(float)
    close_1d = df_1d["close"].astype(float) if len(df_1d) else close_1h

    trend_1h = _trend(close_1h, 34)
    trend_1d = _trend(close_1d, 21)
    migration = getattr(context, "value_migration", "unknown")
    location = getattr(context, "price_location", "unknown")
    auction_regime = getattr(context, "regime", "unknown")

    if migration == "up" and trend_1h in ("up", "transition") and trend_1d != "down":
        direction = "long"
        regime = "bull_continuation"
    elif migration == "down" and trend_1h in ("down", "transition") and trend_1d != "up":
        direction = "short"
        regime = "bear_continuation"
    elif location == "inside_value" or migration == "flat":
        direction = "two_way"
        regime = "balance_rotation"
    elif trend_1h != trend_1d:
        direction = "two_way"
        regime = "transition"
    else:
        direction = "neutral"
        regime = auction_regime

    long_mode = "normal"
    short_mode = "normal"
    if direction == "short" or (migration == "down" and trend_1h != "up"):
        long_mode = "reversal_proof_required"
    if direction == "long" or (migration == "up" and trend_1h != "down"):
        short_mode = "reversal_proof_required"
    if regime == "balance_rotation":
        long_mode = "rotation_required"
        short_mode = "rotation_required"

    value_state = f"{migration}/{location}/{auction_regime}"
    reason = (
        f"bias={direction}; regime={regime}; trend_1d={trend_1d}; "
        f"trend_1h={trend_1h}; value={value_state}"
    )
    return MarketBias(
        direction=direction,
        regime=regime,
        trend_1d=trend_1d,
        trend_1h=trend_1h,
        value_state=value_state,
        location=location,
        long_mode=long_mode,
        short_mode=short_mode,
        reason=reason,
    )
