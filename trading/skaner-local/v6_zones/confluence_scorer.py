"""Confluence scorer — aggregates zones from multiple tools.

For each timestamp, takes zones from order_blocks + vwap + htf_levels (and more later)
and identifies HIGH-CONFLUENCE zones where 3+ tools overlap.

Algorithm:
  1. Collect all active zones from each tool
  2. Discretize price space into buckets (default 0.1% width)
  3. Score each bucket by sum of overlapping zone strengths × tool count multiplier
  4. Group adjacent high-score buckets into "merged confluence zones"
  5. Return ranked list

Confluence zone strength formula:
  score = sum(zone.strength) × log(1 + n_unique_tools)
  This rewards diversity (3 tools agreeing > 1 strong tool alone).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd


@dataclass
class ConfluenceZone:
    top: float
    bottom: float
    type: str          # 'bull' / 'bear' / 'neutral' (majority vote)
    score: float       # aggregate confluence strength
    n_tools: int       # how many distinct tools overlap
    sources: list[str] = field(default_factory=list)

    @property
    def center(self) -> float:
        return (self.top + self.bottom) / 2

    @property
    def width_pct(self) -> float:
        return (self.top - self.bottom) / self.center


def _bucket_idx(price: float, ref_price: float, bucket_pct: float) -> int:
    """Map price to discrete bucket index relative to ref_price."""
    return int(round((price - ref_price) / (ref_price * bucket_pct)))


def score_confluence(
    zones: list[dict],
    ref_price: float,
    bucket_pct: float = 0.001,           # 0.1% bucket width
    min_score: float = 1.5,              # minimum aggregate score to qualify
    min_unique_tools: int = 2,           # need 2+ different tools
    max_distance_pct: float = 0.05,      # only consider zones within ±5% of ref price
) -> list[ConfluenceZone]:
    """Aggregate zones into confluence zones.

    Args:
      zones: list of dicts with keys top, bottom, source, type, strength
      ref_price: current price for distance filtering
      bucket_pct: bucket width as fraction of ref_price
      min_score: threshold for confluence
      min_unique_tools: minimum distinct tools required
      max_distance_pct: ignore zones beyond this distance from ref_price

    Returns sorted list of ConfluenceZone (descending by score).
    """
    if not zones:
        return []

    # Filter zones near current price
    nearby = [
        z for z in zones
        if abs((z["top"] + z["bottom"]) / 2 - ref_price) / ref_price <= max_distance_pct
    ]
    if not nearby:
        return []

    # Discretize each zone into buckets it spans
    bucket_data: dict[int, dict] = {}  # bucket_idx -> {strength, types, sources}

    for z in nearby:
        bot_idx = _bucket_idx(z["bottom"], ref_price, bucket_pct)
        top_idx = _bucket_idx(z["top"], ref_price, bucket_pct)
        # Add the source family (e.g. 'order_block' from 'order_block', or 'vwap' from 'vwap_d')
        src_family = z["source"].split("_")[0]
        for b in range(bot_idx, top_idx + 1):
            if b not in bucket_data:
                bucket_data[b] = {"strength": 0.0, "types": [], "sources": set()}
            bucket_data[b]["strength"] += z["strength"]
            bucket_data[b]["types"].append(z["type"])
            bucket_data[b]["sources"].add(src_family)

    if not bucket_data:
        return []

    # Compute final score per bucket: strength × log(1 + n_tools)
    for b, data in bucket_data.items():
        n_tools = len(data["sources"])
        data["score"] = data["strength"] * math.log(1 + n_tools)
        data["n_tools"] = n_tools

    # Filter qualifying buckets
    qualifying = {
        b: d for b, d in bucket_data.items()
        if d["score"] >= min_score and d["n_tools"] >= min_unique_tools
    }
    if not qualifying:
        return []

    # Group adjacent buckets into merged zones
    sorted_buckets = sorted(qualifying.keys())
    groups: list[list[int]] = [[sorted_buckets[0]]]
    for b in sorted_buckets[1:]:
        if b - groups[-1][-1] <= 1:  # adjacent
            groups[-1].append(b)
        else:
            groups.append([b])

    # Convert groups to ConfluenceZone
    results: list[ConfluenceZone] = []
    for grp in groups:
        bot_b = grp[0]
        top_b = grp[-1]
        # Aggregate sources and types
        all_types = []
        all_sources = set()
        max_score = 0.0
        max_n = 0
        for b in grp:
            d = bucket_data[b]
            all_types.extend(d["types"])
            all_sources.update(d["sources"])
            if d["score"] > max_score:
                max_score = d["score"]
            if d["n_tools"] > max_n:
                max_n = d["n_tools"]
        # Majority vote for type
        type_counts: dict[str, int] = {}
        for t in all_types:
            type_counts[t] = type_counts.get(t, 0) + 1
        majority_type = max(type_counts, key=type_counts.get)

        bottom_price = ref_price * (1 + bot_b * bucket_pct - bucket_pct / 2)
        top_price = ref_price * (1 + top_b * bucket_pct + bucket_pct / 2)

        results.append(
            ConfluenceZone(
                top=top_price,
                bottom=bottom_price,
                type=majority_type,
                score=round(max_score, 3),
                n_tools=max_n,
                sources=sorted(all_sources),
            )
        )

    return sorted(results, key=lambda x: x.score, reverse=True)


def collect_zones_at_time(
    ts: pd.Timestamp,
    df_1h: pd.DataFrame,
    df_1d: pd.DataFrame,
    ob_zones: pd.DataFrame,
    vwap_d_df: pd.DataFrame,
    vwap_w_df: pd.DataFrame,
) -> list[dict]:
    """Gather active zones from all tools at given timestamp."""
    from .zones.vwap_anchored import vwap_zones_at_time
    from .zones.htf_levels import htf_levels_at_time

    zones: list[dict] = []

    # 1. Active order blocks (formed before ts AND not mitigated by ts)
    if len(ob_zones) > 0:
        ob_active = ob_zones[
            (ob_zones["ts_formed"] <= ts) & (~ob_zones["mitigated"])
        ]
        for _, ob in ob_active.iterrows():
            zones.append({
                "top": ob["top"],
                "bottom": ob["bottom"],
                "source": ob["source"],
                "type": ob["type"],
                "strength": ob["strength"],
            })

    # 2. VWAP zones (daily and weekly)
    zones.extend(vwap_zones_at_time(vwap_d_df, ts))
    weekly_zones = vwap_zones_at_time(vwap_w_df, ts)
    # rename source to differentiate
    for z in weekly_zones:
        z["source"] = z["source"].replace("vwap_d", "vwap_w")
    zones.extend(weekly_zones)

    # 3. HTF levels
    zones.extend(htf_levels_at_time(df_1h, df_1d, ts))

    return zones


if __name__ == "__main__":
    import sys
    from pathlib import Path

    # Allow direct execution from project root
    sys.path.insert(0, str(Path(__file__).parent.parent))
    sys.path.insert(0, str(Path(__file__).parent))
    from v6_zones.data_fetcher import load_klines
    from v6_zones.zones.order_blocks import find_order_blocks
    from v6_zones.zones.vwap_anchored import compute_anchored_vwap, vwap_zones_at_time
    from v6_zones.zones.htf_levels import htf_levels_at_time

    df_1h = load_klines("BTC", "1h")
    df_1d = load_klines("BTC", "1d")

    ob_zones = find_order_blocks(df_1h)
    vwap_d_df = compute_anchored_vwap(df_1h, "daily")
    vwap_w_df = compute_anchored_vwap(df_1h, "weekly")

    last_ts = df_1h.iloc[-1]["ts"]
    last_close = df_1h.iloc[-1]["close"]

    # Collect zones manually (collect_zones_at_time imports got tangled; do inline)
    zones: list[dict] = []
    ob_active = ob_zones[(ob_zones["ts_formed"] <= last_ts) & (~ob_zones["mitigated"])]
    for _, ob in ob_active.iterrows():
        zones.append({"top": ob["top"], "bottom": ob["bottom"], "source": ob["source"],
                      "type": ob["type"], "strength": ob["strength"]})
    zones.extend(vwap_zones_at_time(vwap_d_df, last_ts))
    weekly_z = vwap_zones_at_time(vwap_w_df, last_ts)
    for z in weekly_z:
        z["source"] = z["source"].replace("vwap_d", "vwap_w")
    zones.extend(weekly_z)
    zones.extend(htf_levels_at_time(df_1h, df_1d, last_ts))

    print(f"BTC at {last_ts}, close=${last_close:,.1f}")
    print(f"Total raw zones collected: {len(zones)}\n")

    confluence = score_confluence(zones, last_close, min_score=1.0, min_unique_tools=2)
    print(f"Confluence zones (score>=1.0, n_tools>=2): {len(confluence)}\n")

    for cz in confluence:
        dist = (cz.center - last_close) / last_close * 100
        print(f"  {cz.type:8s} ${cz.bottom:>9,.1f} - ${cz.top:>9,.1f}  "
              f"score={cz.score:5.2f}  tools={cz.n_tools}  ({dist:+.2f}% away)")
        print(f"    sources: {', '.join(cz.sources)}")
