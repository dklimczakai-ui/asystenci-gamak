"""Playbook router for V6.2.

The router decides what kind of trade a signal is allowed to be. Counter-auction
entries must prove reversal; trend entries must align with value migration;
balance entries need rotation context.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class RouteDecision:
    allowed: bool
    playbook: str
    reason: str
    required_proof: str

    def to_dict(self) -> dict:
        return asdict(self)


def _number(value, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _of_values(of_state: dict | None) -> dict:
    of_state = of_state or {}
    of_5m = of_state.get("of_5m", {}) or {}
    return {
        "cvd": _number(of_5m.get("cvd")),
        "cvd_ratio": _number(of_5m.get("cvd_ratio")),
        "normalized": "cvd_ratio" in of_5m,
        "taker": _number(of_5m.get("taker_buy_ratio"), 0.5),
        "whale": _number(of_5m.get("whale_net")),
        "aggr": _number(of_state.get("aggressive_flow_ratio_60s"), 0.5),
        "absorption": _number(of_state.get("absorption_score_5m")),
        "freshness": _number(of_state.get("freshness_sec"), 999.0),
    }


def _has_reversal_proof(direction: str, of_state: dict | None, trigger: str | None, context) -> tuple[bool, str]:
    v = _of_values(of_state)
    fresh = v["freshness"] <= 20
    location = getattr(context, "price_location", "unknown")
    migration = getattr(context, "value_migration", "unknown")

    if direction == "LONG":
        cvd_flip = (
            v["cvd_ratio"] > 0.08 if v["normalized"] else v["cvd"] > 30_000
        ) and v["taker"] >= 0.55
        aggression = v["aggr"] >= 0.56 and v["taker"] >= 0.52
        absorption_limit = 3.0 if v["normalized"] else 1_000_000
        absorption = v["absorption"] > absorption_limit and location in ("below_value", "inside_value")
        reclaim = migration != "down" and location in ("inside_value", "above_value")
        ok = fresh and (cvd_flip or aggression or absorption) and (trigger == "bull" or reclaim)
        return ok, (
            f"long_reversal_proof fresh={fresh} cvd={v['cvd']:.0f} cvd_ratio={v['cvd_ratio']:.3f} "
            f"taker={v['taker']:.2f} aggr={v['aggr']:.2f} absorption={v['absorption']:.0f} "
            f"location={location} migration={migration}"
        )

    cvd_flip = (
        v["cvd_ratio"] < -0.08 if v["normalized"] else v["cvd"] < -30_000
    ) and v["taker"] <= 0.45
    aggression = v["aggr"] <= 0.44 and v["taker"] <= 0.48
    absorption_limit = 3.0 if v["normalized"] else 1_000_000
    absorption = v["absorption"] > absorption_limit and location in ("above_value", "inside_value")
    reject = migration != "up" and location in ("inside_value", "below_value")
    ok = fresh and (cvd_flip or aggression or absorption) and (trigger == "bear" or reject)
    return ok, (
        f"short_reversal_proof fresh={fresh} cvd={v['cvd']:.0f} cvd_ratio={v['cvd_ratio']:.3f} "
        f"taker={v['taker']:.2f} aggr={v['aggr']:.2f} absorption={v['absorption']:.0f} "
        f"location={location} migration={migration}"
    )


def route_playbook(direction: str, matched, context, market_bias, of_state: dict | None, trigger: str | None) -> RouteDecision:
    sources = set(getattr(matched, "sources", []) or [])
    score = float(getattr(matched, "score", 0.0) or 0.0)
    tools = int(getattr(matched, "n_tools", 0) or 0)
    side = direction.upper()
    side_mode = market_bias.long_mode if side == "LONG" else market_bias.short_mode

    aligned = (
        side == "LONG" and market_bias.direction == "long"
    ) or (
        side == "SHORT" and market_bias.direction == "short"
    )

    if aligned:
        if "fvg" in sources or "single" in sources:
            return RouteDecision(True, "PB2_TREND_FVG_RETEST", f"aligned_trend: {market_bias.reason}", "trend_alignment")
        if "vwap" in sources or "vp" in sources:
            return RouteDecision(True, "PB1_TREND_VALUE_RETEST", f"aligned_value_retest: {market_bias.reason}", "trend_alignment")
        return RouteDecision(True, "PB1_TREND_CONTINUATION", f"aligned_legacy: {market_bias.reason}", "trend_alignment")

    if side_mode == "reversal_proof_required":
        ok, proof = _has_reversal_proof(side, of_state, trigger, context)
        if ok and score >= 8.0 and tools >= 4:
            return RouteDecision(True, "PB4_REVERSAL_PROOF", f"{proof}; {market_bias.reason}", "reversal_proof")
        return RouteDecision(False, "PB4_REVERSAL_PROOF", f"missing_reversal_proof: {proof}; {market_bias.reason}", "reversal_proof")

    if side_mode == "rotation_required":
        ok, proof = _has_reversal_proof(side, of_state, trigger, context)
        has_value_tool = bool({"vwap", "vp", "round"} & sources)
        if ok and has_value_tool and score >= 6.0:
            return RouteDecision(True, "PB3_VALUE_ROTATION", f"{proof}; {market_bias.reason}", "rotation_proof")
        return RouteDecision(False, "PB3_VALUE_ROTATION", f"missing_rotation_proof: {proof}; value_tool={has_value_tool}; {market_bias.reason}", "rotation_proof")

    if "fvg" in sources or "single" in sources:
        return RouteDecision(True, "PB2_FVG_SINGLE_PRINT_RETEST", f"neutral_fvg: {market_bias.reason}", "local_structure")
    if "vwap" in sources or "vp" in sources:
        return RouteDecision(True, "PB3_VWAP_POC_RETEST", f"neutral_value: {market_bias.reason}", "local_value")
    return RouteDecision(False, "PB0_NO_EDGE", f"no_playbook_edge: {market_bias.reason}", "none")
