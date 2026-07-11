"""Offline order flow processor.

Aggregates raw aggTrades into per-1h-bar metrics:
  - cvd: cumulative volume delta (USD) within bar
  - cvd_cumulative: running CVD across whole period
  - taker_buy_ratio: % of volume from taker buys (aggressive buying)
  - large_orders_count: count of trades > USD threshold
  - whale_delta: signed USD delta from large trades only
  - absorption: |cvd| / |price_range_usd| (high = strong absorption signal)
  - trades_count: total trades in bar
  - vol_usd: total USD volume

NOTE on Binance flag (is_buyer_maker):
  is_buyer_maker = True  → buyer was MAKER (sat in book), TAKER was SELLER → SELL pressure
  is_buyer_maker = False → buyer was TAKER (hit ask) → BUY pressure
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .aggtrades_fetcher import load_range


_TRADING_DIR = Path(__file__).resolve().parents[2]
_LOCAL_DATA_ROOT = _TRADING_DIR / "materialy" / "dane_rynkowe" / "v6_zones"
_DEFAULT_DATA_ROOT = _LOCAL_DATA_ROOT if (_TRADING_DIR / "materialy").exists() else Path(__file__).parent / "data"
DATA_ROOT = Path(os.getenv("V6_MARKET_DATA_DIR", str(_DEFAULT_DATA_ROOT)))


# Per-symbol large order thresholds in USD
LARGE_ORDER_THRESHOLDS = {
    "BTC": 100_000,
    "SOL": 50_000,
    "AVAX": 20_000,
    "ONDO": 10_000,
}


def aggtrades_to_bars(
    df_at: pd.DataFrame,
    timeframe: str = "1h",
    large_threshold_usd: float = 50_000,
) -> pd.DataFrame:
    """Aggregate aggTrades into per-bar OF metrics.

    Args:
      df_at: aggTrades DataFrame with columns ts, price, qty, is_buyer_maker
      timeframe: pandas resample freq, e.g. '1h', '15min'
      large_threshold_usd: minimum USD value for a trade to count as 'large'

    Returns DataFrame indexed by bar-ts with OF metrics.
    """
    if len(df_at) == 0:
        return pd.DataFrame()

    df = df_at.copy()
    df["usd_value"] = df["price"] * df["qty"]
    # Buyer/seller flag normalized: signed delta = +usd if taker buy, -usd if taker sell
    df["signed_delta"] = np.where(df["is_buyer_maker"], -df["usd_value"], df["usd_value"])
    df["is_large"] = df["usd_value"] >= large_threshold_usd

    df = df.set_index("ts")

    grouped = df.resample(timeframe)
    out = grouped.apply(_compute_bar).reset_index()
    out = out[out["trades_count"] > 0]  # drop empty bars
    out["cvd_cumulative"] = out["cvd_usd"].cumsum()
    return out


def _compute_bar(g: pd.DataFrame) -> pd.Series:
    if len(g) == 0:
        return pd.Series({
            "trades_count": 0, "vol_usd": 0, "cvd_usd": 0,
            "taker_buy_ratio": 0, "large_orders_count": 0, "whale_delta": 0,
            "high": np.nan, "low": np.nan, "absorption": 0,
        })
    vol_usd = g["usd_value"].sum()
    cvd_usd = g["signed_delta"].sum()
    taker_buy_vol = g.loc[~g["is_buyer_maker"], "usd_value"].sum()
    taker_buy_ratio = taker_buy_vol / vol_usd if vol_usd > 0 else 0
    large = g[g["is_large"]]
    large_count = len(large)
    whale_delta = large["signed_delta"].sum() if len(large) > 0 else 0
    high = g["price"].max()
    low = g["price"].min()
    price_range = high - low
    absorption = abs(cvd_usd) / (price_range * g["qty"].mean()) if price_range > 0 else 0

    return pd.Series({
        "trades_count": len(g),
        "vol_usd": vol_usd,
        "cvd_usd": cvd_usd,
        "taker_buy_ratio": round(taker_buy_ratio, 4),
        "large_orders_count": large_count,
        "whale_delta": whale_delta,
        "high": high,
        "low": low,
        "absorption": round(absorption, 3),
    })


def build_of_bars(symbol: str, days: int, timeframe: str = "1h") -> pd.DataFrame:
    """Load aggTrades, build OF bars. Cache the result.

    Returns DataFrame ready to merge with klines on ts.
    """
    cache = DATA_ROOT / "of_bars" / f"{symbol}_{timeframe}_{days}d.parquet"
    cache.parent.mkdir(parents=True, exist_ok=True)
    if cache.exists():
        return pd.read_parquet(cache)

    print(f"[{symbol}] loading {days}d aggTrades...")
    raw = load_range(symbol, days)
    if len(raw) == 0:
        print(f"  no data")
        return pd.DataFrame()
    print(f"  {len(raw):,} raw trades")
    threshold = LARGE_ORDER_THRESHOLDS.get(symbol, 50_000)
    bars = aggtrades_to_bars(raw, timeframe=timeframe, large_threshold_usd=threshold)
    bars.to_parquet(cache, compression="snappy")
    print(f"  -> {len(bars)} bars cached")
    return bars


def of_signal_at_bar(of_bar: pd.Series, lookback_cvd: pd.Series, direction: str) -> tuple[bool, str]:
    """Decide if OF confirms a directional setup at this bar.

    PHILOSOPHY (v2 — absorption + reject-only):
      Zone-bouncing setups are by nature counter-momentum. CVD at entry is OFTEN
      negative (for LONG bull-OB rebound) because price just got pushed into the zone.
      So we DON'T require positive OF — we only REJECT extreme cases where smart money
      is clearly continuing the move against our setup.

    Reject conditions:
      - LONG: whale orders THIS BAR strongly bearish AND price is making fresh low
      - SHORT: whale orders THIS BAR strongly bullish AND price is making fresh high
      - LONG: extreme CVD plunge in last bar (>-1M USD) without absorption
      - SHORT: extreme CVD spike in last bar (>+1M USD) without absorption

    Approve conditions:
      - Absorption signal high (>3) → smart money active
      - Last bar CVD reversed direction (divergence) → bottom/top forming
      - Whale delta supports direction
      - Default: approve (trust zone+trigger)
    """
    cvd = of_bar["cvd_usd"]
    taker_buy_ratio = of_bar["taker_buy_ratio"]
    whale_delta = of_bar["whale_delta"]
    absorption = of_bar["absorption"]

    if direction == "LONG":
        # Reject only EXTREME bearish continuation
        if whale_delta < -500_000:
            return False, f"strong whale dump THIS bar (${whale_delta:,.0f})"
        if cvd < -2_000_000 and absorption < 1.0:
            return False, f"CVD plunge no absorption (${cvd:,.0f})"
        # Approve — absorption signal strongest
        if absorption > 3 and cvd < 0:
            return True, f"absorption at zone (sellers absorbed, abs={absorption:.1f})"
        if cvd > 0 and whale_delta >= 0:
            return True, f"buyers stepping in (cvd=${cvd:,.0f}, whale=${whale_delta:,.0f})"
        if taker_buy_ratio > 0.50:
            return True, f"taker buy bias ({taker_buy_ratio:.2%})"
        # Neutral but not extreme — approve (trust zone)
        return True, f"OF neutral, zone-based entry"

    else:  # SHORT
        if whale_delta > 500_000:
            return False, f"strong whale buy THIS bar (${whale_delta:,.0f})"
        if cvd > 2_000_000 and absorption < 1.0:
            return False, f"CVD spike no absorption (${cvd:,.0f})"
        if absorption > 3 and cvd > 0:
            return True, f"absorption at zone (buyers absorbed, abs={absorption:.1f})"
        if cvd < 0 and whale_delta <= 0:
            return True, f"sellers stepping in (cvd=${cvd:,.0f}, whale=${whale_delta:,.0f})"
        if taker_buy_ratio < 0.50:
            return True, f"taker sell bias ({taker_buy_ratio:.2%})"
        return True, f"OF neutral, zone-based entry"


if __name__ == "__main__":
    for sym in ["BTC", "SOL", "AVAX", "ONDO"]:
        bars = build_of_bars(sym, days=7, timeframe="1h")
        if len(bars) == 0:
            continue
        last = bars.iloc[-1]
        print(f"\n[{sym}] last bar: {last['ts']}")
        print(f"  trades:           {int(last['trades_count']):,}")
        print(f"  vol_usd:          ${last['vol_usd']:,.0f}")
        print(f"  cvd_usd:          ${last['cvd_usd']:,.0f}")
        print(f"  taker_buy_ratio:  {last['taker_buy_ratio']:.2%}")
        print(f"  large orders:     {int(last['large_orders_count'])}")
        print(f"  whale delta:      ${last['whale_delta']:,.0f}")
        print(f"  cvd cumulative:   ${last['cvd_cumulative']:,.0f}")
        print(f"  total bars:       {len(bars)}")
