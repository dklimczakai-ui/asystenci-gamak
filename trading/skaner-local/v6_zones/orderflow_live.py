"""Live OF reader + normalized Gate gate logic for v6.1.

Reads /opt/scanner/state/of_live/{SYMBOL}.json (refreshed by of_state_writer).
Applies strict gate to entry decisions:

  Every entry must have a live orderflow trigger.
  High confluence / OB / zone score is only a location filter, never approval.

Reject conditions (LONG):
  - whale_net_5m < -$200k AND cvd_5m strongly negative
  - aggressive_flow_60s < 0.30 (massive sell pressure last 1m)
  - liquidations_5m_long > $X (long squeeze in progress)

Required positive trigger (LONG):
  - taker_buy_ratio_5m >= 0.55 AND cvd_5m > 0 OR
  - aggressive_flow_60s >= 0.58 AND cvd_5m > 0 OR
  - absorption_score_5m > 3 AND cvd_5m >= 0

Symmetric for SHORT.

Freshness: snapshot must be < 90s old. Else "stale, reject".
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

OF_DIR = Path(os.getenv("V61_OF_STATE_DIR", "/opt/scanner/state/of_live"))
MAX_AGE_SEC = 90  # snapshot stale if older than this
MIN_TRADES_5M = int(os.getenv("V61_OF_MIN_TRADES_5M", "20"))
MIN_VOLUME_5M_USDT = float(os.getenv("V61_OF_MIN_VOLUME_5M_USDT", "1000"))


def _number(value, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def load_of_state(symbol: str) -> dict | None:
    """Load latest OF snapshot for symbol. Returns None if missing or stale."""
    p = OF_DIR / f"{symbol}.json"
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    # Freshness check: ts_ms vs now
    ts_ms = data.get("ts_ms", 0)
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    snapshot_age_sec = max(0.0, (now_ms - ts_ms) / 1000)
    trade_age_sec = _number(data.get("freshness_sec"), 9999)
    age_sec = max(snapshot_age_sec, trade_age_sec)
    if age_sec > MAX_AGE_SEC:
        data["_stale"] = True
        data["_age_sec"] = round(age_sec, 1)
    if not data.get("connection_ok"):
        data["_disconnected"] = True
    return data


def _legacy_of_gate(state: dict | None, direction: str, confluence_score: float) -> tuple[bool, str]:
    """Decide if OF allows the entry.

    Args:
      state: OF snapshot dict (or None if missing)
      direction: "LONG" or "SHORT"
      confluence_score: from confluence_scorer (zone strength)

    Returns: (allow, reason)
    """
    if state is None:
        return False, "no_of_state_file"

    if state.get("_stale"):
        return False, f"of_stale_{state.get('_age_sec', '?')}s"

    if state.get("_disconnected"):
        return False, "of_ws_disconnected"

    of5 = state.get("of_5m", {})
    of15 = state.get("of_15m", {})
    cvd_5m = of5.get("cvd", 0.0)
    cvd_15m = of15.get("cvd", 0.0)
    taker_5m = of5.get("taker_buy_ratio", 0.5)
    whale_net_5m = of5.get("whale_net", 0.0)
    aggressive = state.get("aggressive_flow_ratio_60s", 0.5)
    absorption = state.get("absorption_score_5m", 0.0)

    # ----- REJECT EXTREMES (applies to all confluence levels) -----
    if direction == "LONG":
        # Long-side adverse: massive whale dump + cvd plunge
        if whale_net_5m < -200_000 and cvd_5m < -50_000:
            return False, f"reject_extreme_whale_dump (whale_net=${whale_net_5m:,.0f}, cvd_5m=${cvd_5m:,.0f})"
        # Massive sell pressure last minute
        if aggressive < 0.25:
            return False, f"reject_extreme_sell_flow (aggressive_60s={aggressive:.2%})"
        # Large 15m bearish trend with low absorption
        if cvd_15m < -500_000 and absorption < 1.0:
            return False, f"reject_15m_bear_trend_no_absorption (cvd_15m=${cvd_15m:,.0f})"
    else:  # SHORT
        if whale_net_5m > 200_000 and cvd_5m > 50_000:
            return False, f"reject_extreme_whale_buy (whale_net=${whale_net_5m:,.0f})"
        if aggressive > 0.75:
            return False, f"reject_extreme_buy_flow (aggressive_60s={aggressive:.2%})"
        if cvd_15m > 500_000 and absorption < 1.0:
            return False, f"reject_15m_bull_trend_no_absorption (cvd_15m=${cvd_15m:,.0f})"

    # ----- EVERY TRADE REQUIRES LIVE OF TRIGGER -----
    if direction == "LONG":
        if taker_5m >= 0.55 and cvd_5m > 0:
            return True, f"real_long_of_trigger taker={taker_5m:.2%} cvd5m=${cvd_5m:,.0f}"
        if aggressive >= 0.58 and cvd_5m > 0:
            return True, f"real_long_of_trigger aggressive={aggressive:.2%} cvd5m=${cvd_5m:,.0f}"
        if absorption > 3 and cvd_5m >= 0:
            return True, f"real_long_absorption absorption={absorption:.1f} cvd5m=${cvd_5m:,.0f}"
        return False, (
            f"no_real_long_of_trigger score={confluence_score:.2f} "
            f"taker={taker_5m:.2f} aggr={aggressive:.2f} "
            f"cvd5={cvd_5m:.0f} cvd15={cvd_15m:.0f} whale={whale_net_5m:.0f} abs={absorption:.1f}"
        )
    else:  # SHORT
        if taker_5m <= 0.45 and cvd_5m < 0:
            return True, f"real_short_of_trigger taker_sell={1-taker_5m:.2%} cvd5m=${cvd_5m:,.0f}"
        if aggressive <= 0.42 and cvd_5m < 0:
            return True, f"real_short_of_trigger aggressive={aggressive:.2%} cvd5m=${cvd_5m:,.0f}"
        if absorption > 3 and cvd_5m <= 0:
            return True, f"real_short_absorption absorption={absorption:.1f} cvd5m=${cvd_5m:,.0f}"
        return False, (
            f"no_real_short_of_trigger score={confluence_score:.2f} "
            f"taker={taker_5m:.2f} aggr={aggressive:.2f} "
            f"cvd5={cvd_5m:.0f} cvd15={cvd_15m:.0f} whale={whale_net_5m:.0f} abs={absorption:.1f}"
        )


def of_gate(state: dict | None, direction: str, confluence_score: float) -> tuple[bool, str]:
    """Fail-closed gate używający relacji wolumenowych dla natywnego feedu Gate."""
    if state is None or state.get("source") != "gate_futures_trades":
        return _legacy_of_gate(state, direction, confluence_score)
    if state.get("_stale"):
        return False, f"of_stale_{state.get('_age_sec', '?')}s"
    if state.get("_disconnected"):
        return False, "of_ws_disconnected"

    direction = direction.upper()
    of5 = state.get("of_5m", {}) or {}
    of15 = state.get("of_15m", {}) or {}
    trades_5m = int(of5.get("trades") or 0)
    volume_5m = float(of5.get("vol") or 0.0)
    if trades_5m < MIN_TRADES_5M or volume_5m < MIN_VOLUME_5M_USDT:
        return False, f"of_warming_up trades={trades_5m} volume={volume_5m:.0f}"

    cvd_ratio_5m = _number(of5.get("cvd_ratio"))
    cvd_ratio_15m = _number(of15.get("cvd_ratio"))
    taker_5m = _number(of5.get("taker_buy_ratio"), 0.5)
    whale_ratio = _number(of5.get("whale_net_ratio"))
    aggressive = _number(state.get("aggressive_flow_ratio_60s"), 0.5)
    absorption = _number(state.get("absorption_score_5m"))

    if direction == "LONG":
        if whale_ratio < -0.30 and cvd_ratio_5m < -0.20:
            return False, f"reject_extreme_whale_dump whale_ratio={whale_ratio:.2f} cvd_ratio={cvd_ratio_5m:.2f}"
        if aggressive < 0.25:
            return False, f"reject_extreme_sell_flow aggressive={aggressive:.2%}"
        if cvd_ratio_15m < -0.25 and absorption < 1.0:
            return False, f"reject_15m_bear_trend cvd_ratio={cvd_ratio_15m:.2f}"
        if taker_5m >= 0.55 and cvd_ratio_5m > 0:
            return True, f"gate_long_of_trigger taker={taker_5m:.2%} cvd_ratio={cvd_ratio_5m:.3f}"
        if aggressive >= 0.58 and cvd_ratio_5m > 0:
            return True, f"gate_long_of_trigger aggressive={aggressive:.2%} cvd_ratio={cvd_ratio_5m:.3f}"
        if absorption > 3 and cvd_ratio_5m >= 0:
            return True, f"gate_long_absorption absorption={absorption:.1f} cvd_ratio={cvd_ratio_5m:.3f}"
    else:
        if whale_ratio > 0.30 and cvd_ratio_5m > 0.20:
            return False, f"reject_extreme_whale_buy whale_ratio={whale_ratio:.2f} cvd_ratio={cvd_ratio_5m:.2f}"
        if aggressive > 0.75:
            return False, f"reject_extreme_buy_flow aggressive={aggressive:.2%}"
        if cvd_ratio_15m > 0.25 and absorption < 1.0:
            return False, f"reject_15m_bull_trend cvd_ratio={cvd_ratio_15m:.2f}"
        if taker_5m <= 0.45 and cvd_ratio_5m < 0:
            return True, f"gate_short_of_trigger taker_sell={1-taker_5m:.2%} cvd_ratio={cvd_ratio_5m:.3f}"
        if aggressive <= 0.42 and cvd_ratio_5m < 0:
            return True, f"gate_short_of_trigger aggressive={aggressive:.2%} cvd_ratio={cvd_ratio_5m:.3f}"
        if absorption > 3 and cvd_ratio_5m <= 0:
            return True, f"gate_short_absorption absorption={absorption:.1f} cvd_ratio={cvd_ratio_5m:.3f}"

    return False, (
        f"no_gate_{direction.lower()}_of_trigger score={confluence_score:.2f} "
        f"taker={taker_5m:.2f} aggr={aggressive:.2f} cvd_ratio5={cvd_ratio_5m:.3f} "
        f"cvd_ratio15={cvd_ratio_15m:.3f} whale_ratio={whale_ratio:.3f} abs={absorption:.1f}"
    )


if __name__ == "__main__":
    # Quick test - print all available OF states
    import sys

    for sym in ["SOL", "AVAX", "PENDLE"]:
        state = load_of_state(sym)
        print(f"\n=== {sym} ===")
        if state is None:
            print("  no state file")
            continue
        print(f"  connection_ok: {state.get('connection_ok')}")
        print(f"  freshness_sec: {state.get('freshness_sec')}")
        print(f"  last_price:    {state.get('last_price')}")
        print(f"  session_cvd:   {state.get('session_cvd')}")
        of5 = state.get("of_5m", {})
        of15 = state.get("of_15m", {})
        print(f"  5m:  trades={of5.get('trades')}  cvd=${of5.get('cvd', 0):,.0f}  taker_buy={of5.get('taker_buy_ratio', 0):.2%}  whale_net=${of5.get('whale_net', 0):,.0f}")
        print(f"  15m: trades={of15.get('trades')}  cvd=${of15.get('cvd', 0):,.0f}  taker_buy={of15.get('taker_buy_ratio', 0):.2%}")
        print(f"  aggressive_60s: {state.get('aggressive_flow_ratio_60s'):.2%}")
        print(f"  absorption_5m:  {state.get('absorption_score_5m')}")
        # Test gate
        for direction, score in [("LONG", 4.0), ("LONG", 2.0), ("SHORT", 2.0)]:
            allow, reason = of_gate(state, direction, score)
            mark = "ALLOW" if allow else "REJECT"
            print(f"  gate({direction}, score={score}): {mark}  -- {reason}")
