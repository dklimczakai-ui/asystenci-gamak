"""Auction context for V6.2.

This module turns VWAP/volume profile from passive zones into directional
context. The goal is to avoid taking a local candle trigger against the current
auction unless the setup is explicitly a rotation play.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from v6_zones.zones.vwap_anchored import compute_anchored_vwap


@dataclass
class ProfileLevels:
    poc: float | None
    vah: float | None
    val: float | None
    volume: float


@dataclass
class AuctionContext:
    price: float
    vwap: float | None
    vwap_slope_pct: float | None
    poc: float | None
    vah: float | None
    val: float | None
    prev_poc: float | None
    value_migration: str
    price_location: str
    regime: str
    long_allowed: bool
    short_allowed: bool
    reason: str

    def to_dict(self) -> dict:
        return asdict(self)


def _safe_float(value) -> float | None:
    try:
        if pd.isna(value):
            return None
        return float(value)
    except Exception:
        return None


def _profile_from_bars(df: pd.DataFrame, bucket_pct: float = 0.001, value_area_pct: float = 0.70) -> ProfileLevels:
    if len(df) < 8:
        return ProfileLevels(None, None, None, 0.0)

    ref_price = float(df["close"].mean())
    if ref_price <= 0:
        return ProfileLevels(None, None, None, 0.0)

    min_p = float(df["low"].min())
    max_p = float(df["high"].max())
    bucket_size = ref_price * bucket_pct
    n_buckets = int((max_p - min_p) / bucket_size) + 1
    if n_buckets < 5:
        return ProfileLevels(None, None, None, 0.0)

    centers = min_p + np.arange(n_buckets) * bucket_size + bucket_size / 2
    volumes = np.zeros(n_buckets)

    for _, bar in df.iterrows():
        lo = float(bar["low"])
        hi = float(bar["high"])
        vol = float(bar["volume"])
        if hi <= lo or vol <= 0:
            continue
        bot_idx = max(0, int((lo - min_p) / bucket_size))
        top_idx = min(n_buckets - 1, int((hi - min_p) / bucket_size))
        span = top_idx - bot_idx + 1
        if span > 0:
            volumes[bot_idx : top_idx + 1] += vol / span

    total_vol = float(volumes.sum())
    if total_vol <= 0:
        return ProfileLevels(None, None, None, 0.0)

    poc_idx = int(np.argmax(volumes))
    selected = {poc_idx}
    selected_vol = float(volumes[poc_idx])
    left = poc_idx - 1
    right = poc_idx + 1

    while selected_vol < total_vol * value_area_pct and (left >= 0 or right < len(volumes)):
        left_vol = volumes[left] if left >= 0 else -1
        right_vol = volumes[right] if right < len(volumes) else -1
        if right_vol >= left_vol:
            selected.add(right)
            selected_vol += float(right_vol)
            right += 1
        else:
            selected.add(left)
            selected_vol += float(left_vol)
            left -= 1

    lo_idx = min(selected)
    hi_idx = max(selected)
    return ProfileLevels(
        poc=float(centers[poc_idx]),
        vah=float(centers[hi_idx]),
        val=float(centers[lo_idx]),
        volume=total_vol,
    )


def _latest_vwap(df_1h: pd.DataFrame) -> tuple[float | None, float | None]:
    if len(df_1h) < 8:
        return None, None
    vwap_df = compute_anchored_vwap(df_1h, "daily")
    last = _safe_float(vwap_df.iloc[-1].get("vwap"))
    prev = _safe_float(vwap_df.iloc[-4].get("vwap")) if len(vwap_df) >= 4 else None
    if last is None or prev is None or prev <= 0:
        return last, None
    return last, (last - prev) / prev


def build_auction_context(df_1h: pd.DataFrame, price: float) -> AuctionContext:
    """Build directional auction context from closed 1h bars."""
    if len(df_1h) < 48:
        return AuctionContext(
            price=price,
            vwap=None,
            vwap_slope_pct=None,
            poc=None,
            vah=None,
            val=None,
            prev_poc=None,
            value_migration="unknown",
            price_location="unknown",
            regime="unknown",
            long_allowed=True,
            short_allowed=True,
            reason="insufficient_context",
        )

    current = df_1h.iloc[-24:].copy()
    previous = df_1h.iloc[-48:-24].copy()
    profile = _profile_from_bars(current)
    prev_profile = _profile_from_bars(previous)
    vwap, vwap_slope = _latest_vwap(df_1h)

    poc = profile.poc
    vah = profile.vah
    val = profile.val
    prev_poc = prev_profile.poc

    migration = "unknown"
    if poc is not None and prev_poc is not None and prev_poc > 0:
        delta = (poc - prev_poc) / prev_poc
        if delta > 0.002:
            migration = "up"
        elif delta < -0.002:
            migration = "down"
        else:
            migration = "flat"

    if vah is None or val is None:
        location = "unknown"
    elif price > vah:
        location = "above_value"
    elif price < val:
        location = "below_value"
    else:
        location = "inside_value"

    above_vwap = vwap is not None and price >= vwap * 0.998
    below_vwap = vwap is not None and price <= vwap * 1.002
    vwap_up = vwap_slope is None or vwap_slope >= -0.0005
    vwap_down = vwap_slope is None or vwap_slope <= 0.0005

    long_allowed = not (migration == "down" and not above_vwap)
    short_allowed = not (migration == "up" and not below_vwap)

    if location == "above_value" and migration == "up" and above_vwap:
        regime = "bull_trend"
    elif location == "below_value" and migration == "down" and below_vwap:
        regime = "bear_trend"
    elif location == "inside_value" or migration == "flat":
        regime = "balance"
    else:
        regime = "transition"

    if not vwap_up and price < (vwap or price):
        long_allowed = False
    if not vwap_down and price > (vwap or price):
        short_allowed = False

    reason = (
        f"migration={migration}; location={location}; regime={regime}; "
        f"vwap={'na' if vwap is None else round(vwap, 6)}"
    )
    return AuctionContext(
        price=price,
        vwap=vwap,
        vwap_slope_pct=vwap_slope,
        poc=poc,
        vah=vah,
        val=val,
        prev_poc=prev_poc,
        value_migration=migration,
        price_location=location,
        regime=regime,
        long_allowed=long_allowed,
        short_allowed=short_allowed,
        reason=reason,
    )


def auction_gate(direction: str, context: AuctionContext) -> tuple[bool, str]:
    if direction == "LONG" and not context.long_allowed:
        return False, f"context_blocks_long: {context.reason}"
    if direction == "SHORT" and not context.short_allowed:
        return False, f"context_blocks_short: {context.reason}"
    return True, context.reason


def auction_target_candidates(direction: str, entry: float, context: AuctionContext) -> list[tuple[str, float]]:
    levels = {
        "poc": context.poc,
        "vah": context.vah,
        "val": context.val,
        "vwap": context.vwap,
    }
    candidates: list[tuple[str, float]] = []
    for name, level in levels.items():
        if level is None:
            continue
        if direction == "LONG" and level > entry * 1.001:
            candidates.append((name, level))
        if direction == "SHORT" and level < entry * 0.999:
            candidates.append((name, level))
    if direction == "LONG":
        return sorted(candidates, key=lambda x: x[1])
    return sorted(candidates, key=lambda x: x[1], reverse=True)
