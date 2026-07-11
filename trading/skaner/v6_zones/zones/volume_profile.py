"""Volume Profile — POC + HVN + LVN.

Builds price-volume histogram from rolling window (default 7d on 1h klines).

Outputs:
  - POC (Point of Control): price level with highest volume — strongest "magnet"
  - HVN (High Volume Nodes): top N price clusters — significant S/R
  - LVN (Low Volume Nodes): gaps between HVNs — fast move zones

Algorithm:
  1. Collect last `window_days` of bars
  2. For each bar: distribute its volume across (high - low) range
     (uniform distribution as approximation, lacking aggTrades)
  3. Aggregate volume per price bucket (e.g. 0.1% buckets)
  4. POC = bucket with max volume
  5. HVN = top 3 buckets by volume (must be at least 1.5x average bucket vol)
  6. LVN = local minima between HVNs

Treats POC and HVN as zones (price ± 0.2%).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _build_profile(
    df_bars: pd.DataFrame,
    bucket_pct: float = 0.001,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Build volume histogram.

    Returns (bucket_centers, volumes, ref_price).
    """
    if len(df_bars) == 0:
        return np.array([]), np.array([]), 0.0

    ref_price = df_bars["close"].mean()
    min_p = df_bars["low"].min()
    max_p = df_bars["high"].max()
    bucket_size = ref_price * bucket_pct
    n_buckets = int((max_p - min_p) / bucket_size) + 1
    if n_buckets < 5:
        return np.array([]), np.array([]), ref_price

    bucket_centers = min_p + np.arange(n_buckets) * bucket_size + bucket_size / 2
    volumes = np.zeros(n_buckets)

    for _, bar in df_bars.iterrows():
        lo, hi, vol = float(bar["low"]), float(bar["high"]), float(bar["volume"])
        if hi <= lo or vol <= 0:
            continue
        # Distribute volume uniformly across range
        bot_idx = max(0, int((lo - min_p) / bucket_size))
        top_idx = min(n_buckets - 1, int((hi - min_p) / bucket_size))
        n_buckets_in_range = top_idx - bot_idx + 1
        if n_buckets_in_range > 0:
            vol_per = vol / n_buckets_in_range
            volumes[bot_idx : top_idx + 1] += vol_per

    return bucket_centers, volumes, ref_price


def find_volume_profile_zones(
    df_bars: pd.DataFrame,
    window_bars: int = 168,   # 7 days × 24h on 1h timeframe
    bucket_pct: float = 0.001,
    band_pct: float = 0.002,
    n_hvn: int = 3,
    hvn_min_ratio: float = 1.5,  # HVN must be 1.5x average bucket
) -> pd.DataFrame:
    """Find POC + HVN zones from rolling window.

    Returns DataFrame of zones (top, bottom, source, type, strength).
    """
    if len(df_bars) < window_bars:
        window_bars = len(df_bars)
    window = df_bars.iloc[-window_bars:].copy()
    centers, vols, ref_price = _build_profile(window, bucket_pct=bucket_pct)
    if len(centers) == 0:
        return pd.DataFrame()

    avg_vol = vols.mean()
    last_close = window.iloc[-1]["close"]

    zones: list[dict] = []

    # POC = max volume bucket
    poc_idx = int(np.argmax(vols))
    poc_price = float(centers[poc_idx])
    zones.append({
        "ts_formed": window.iloc[-1]["ts"],
        "type": "neutral",  # POC acts as both attractor and barrier
        "top": poc_price * (1 + band_pct),
        "bottom": poc_price * (1 - band_pct),
        "source": "vp_poc",
        "strength": 0.9,
        "mitigated": False,
    })

    # HVN: top buckets above threshold, well-separated
    sorted_idx = np.argsort(vols)[::-1]
    hvn_added = 0
    used_indices: list[int] = [poc_idx]
    for idx in sorted_idx:
        if hvn_added >= n_hvn:
            break
        if vols[idx] < avg_vol * hvn_min_ratio:
            break
        # Skip if too close to already-added HVN (within 0.5% of price)
        too_close = any(abs(centers[idx] - centers[u]) / ref_price < 0.005 for u in used_indices)
        if too_close:
            continue
        hvn_price = float(centers[idx])
        # Type assignment based on position vs current price
        z_type = "bull" if hvn_price < last_close else "bear"
        zones.append({
            "ts_formed": window.iloc[-1]["ts"],
            "type": z_type,
            "top": hvn_price * (1 + band_pct),
            "bottom": hvn_price * (1 - band_pct),
            "source": "vp_hvn",
            "strength": 0.7,
            "mitigated": False,
        })
        used_indices.append(int(idx))
        hvn_added += 1

    return pd.DataFrame(zones)


def vp_zones_at_time(
    df_1h: pd.DataFrame,
    ts: pd.Timestamp,
    window_bars: int = 168,
) -> list[dict]:
    """Backtest helper: get VP zones using only data up to ts."""
    df_until = df_1h[df_1h["ts"] <= ts]
    if len(df_until) < 24:
        return []
    zones_df = find_volume_profile_zones(df_until, window_bars=window_bars)
    if len(zones_df) == 0:
        return []
    return zones_df.to_dict("records")


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from v6_zones.data_fetcher import load_klines

    df = load_klines("BTC", "1h")
    zones = find_volume_profile_zones(df, window_bars=168)
    last_close = df.iloc[-1]["close"]
    print(f"BTC current: ${last_close:,.1f}")
    print(f"\nVolume Profile zones (last 7d):")
    for _, z in zones.iterrows():
        center = (z["top"] + z["bottom"]) / 2
        dist = (center - last_close) / last_close * 100
        print(f"  {z['source']:7s} {z['type']:8s} ${z['bottom']:>9,.1f}-${z['top']:>9,.1f}  str={z['strength']:.2f}  ({dist:+.2f}%)")
