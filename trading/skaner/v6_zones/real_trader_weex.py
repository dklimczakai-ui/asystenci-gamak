"""v6.1 OF Live - REAL trader on WEEX.

WEEX is the separate v6.1 test account. Gate.io can keep v5/v6.1 side by side,
but WEEX runs the v6.1 logic without Gate/V5 collision guards.

Modes:
  - hourly: full 1h map + 1h trigger, run from v6-weex-real.timer
  - stalk:  1h map + 5m trigger near active zone, run from v61-weex-stalker.timer
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from v6_zones.zones.order_blocks import find_order_blocks, _atr
from v6_zones.zones.vwap_anchored import compute_anchored_vwap, vwap_zones_at_time
from v6_zones.zones.htf_levels import htf_levels_at_time
from v6_zones.zones.fibonacci import fibo_zones_at_time
from v6_zones.zones.volume_profile import vp_zones_at_time
from v6_zones.entry_triggers import find_trigger
from v6_zones.confluence_scorer import score_confluence
from v6_zones.orderflow_live import load_of_state, of_gate
from v6_zones.weex_executor import WeexExecutor
from v6_zones.auction_context import auction_gate, auction_target_candidates, build_auction_context
from v6_zones.fvg_single_prints import fvg_zones_at_time, single_print_proxy_zones_at_time
from v6_zones.market_bias_engine import build_market_bias
from v6_zones.market_universe import (
    DEFAULT_STATE_PATH,
    policy_from_env,
    resolve_universe,
    update_orderflow_watch,
)
from v6_zones.paper_outcome_tracker import record_paper_signal, update_paper_outcomes
from v6_zones.playbook_router import route_playbook
from v6_zones.trade_idea_tracker import register_trade_idea


LEGACY_WEEX_SYMBOLS = ["SOL", "AVAX"]
MIN_CONFLUENCE_SCORE = 4.0  # 2026-05-10 tune: fewer, higher-quality zones
MIN_UNIQUE_TOOLS = 2
MIN_RR = 3.0  # 2026-05-10 tune: fees/slippage require more room
IN_ZONE_PROXIMITY = 0.003
STALK_ZONE_PROXIMITY = float(os.getenv("V61_WEEX_STALK_ZONE_PROXIMITY", "0.006"))
STALK_TF = os.getenv("V61_WEEX_STALK_TF", "5m")
SCAN_MODE = os.getenv("V61_WEEX_SCAN_MODE", "hourly").lower()
EXECUTION_MODE = os.getenv("V61_WEEX_EXECUTION_MODE", "real").lower()
WATCH_AUDIT_COOLDOWN_SEC = int(float(os.getenv("V61_WEEX_WATCH_AUDIT_COOLDOWN_MIN", "30")) * 60)
STATE_PATH = Path(os.getenv("V61_WEEX_LOGIC_STATE_PATH", "/opt/scanner/state/v61_weex_logic_state.json"))
IDEA_STATE_PATH = Path(os.getenv("V62_WEEX_IDEA_STATE_PATH", "/opt/scanner/state/v62_weex_trade_ideas.json"))
PAPER_OUTCOME_STATE_PATH = Path(os.getenv("V62_WEEX_PAPER_OUTCOME_STATE_PATH", "/opt/scanner/state/v62_weex_paper_outcomes.json"))
UNIVERSE_STATE_PATH = Path(os.getenv("V61_UNIVERSE_STATE_PATH", str(DEFAULT_STATE_PATH)))
UNIVERSE_POLICY = policy_from_env()
V62_AUCTION_GATE = os.getenv("V62_WEEX_AUCTION_GATE", "1").lower() not in ("0", "false", "off")
V62_IDEA_TTL_HOURS = float(os.getenv("V62_WEEX_IDEA_TTL_HOURS", "12"))
V62_PB2_MIN_SCORE = float(os.getenv("V62_WEEX_PB2_MIN_SCORE", "6.5"))
V62_PB2_MIN_TOOLS = int(os.getenv("V62_WEEX_PB2_MIN_TOOLS", "4"))
# 2026-07-12: wejscie blizej niz 0.4% od POC/VWAP wewnatrz value = srodek rangu, blok
V62_MID_VALUE_BUFFER_PCT = float(os.getenv("V62_MID_VALUE_BUFFER_PCT", "0.004"))
# 2026-07-12: market kill-switch — przy gwaltownym ruchu BTC nie otwieramy pozycji
# przeciwko ruchowi (HYPE long 11.07 22:37 kupiony w srodku dumpa, SL po 45 min)
V61_KILLSWITCH = os.getenv("V61_KILLSWITCH", "1").lower() not in ("0", "false", "off")
V61_KILLSWITCH_1H_PCT = float(os.getenv("V61_KILLSWITCH_1H_PCT", "1.5"))
V61_KILLSWITCH_4H_PCT = float(os.getenv("V61_KILLSWITCH_4H_PCT", "3.0"))

# ---- v6.3 data-driven entry filters (2026-06-30, from 455-trade historical backtest) ----
# F1 trend-align: counter-1D-trend trades scored exp -0.20R (n=150) vs +0.32R aligned (n=198) -> block counter-trend
# F2 below_value: that auction location bucket scored exp -0.29R (n=100) -> block
# F4 require OB:  Order-Block-confirmed exp +0.81R vs +0.07R without -> optional (cuts ~78% of volume, default OFF)
V63_FILTER_GATE = os.getenv("V63_FILTER_GATE", "1").lower() not in ("0", "false", "off")
V63_TREND_GATE = os.getenv("V63_TREND_GATE", "1").lower() not in ("0", "false", "off")
V63_BLOCK_BELOW_VALUE = os.getenv("V63_BLOCK_BELOW_VALUE", "1").lower() not in ("0", "false", "off")
V63_REQUIRE_OB = os.getenv("V63_REQUIRE_OB", "0").lower() not in ("0", "false", "off")

# ---- v6.3 real execution venue (2026-06-30): route validated signals to Gate.io ----
# WEEX IP-blocked + adapter bugs; Gate.io verified ($636, IP whitelisted). Same signal logic, swap executor.
V61_VENUE = os.getenv("V61_WEEX_EXCHANGE_VENUE", "weex").lower()
V61_REAL_RISK_USD = float(os.getenv("V61_REAL_RISK_USD", "3"))
V61_REAL_MAX_OPEN = int(os.getenv("V61_REAL_MAX_OPEN", "2"))
V61_REAL_MAX_DD = float(os.getenv("V61_REAL_MAX_DD_USD", "15"))

S3_BUCKET = "trading-scanner-state-098456445101"
S3_PREFIX = "v6_1_weex_real"
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")


@dataclass
class PreparedTrade:
    symbol: str
    direction: str
    entry: float
    sl: float
    tp: float
    rr: float
    matched: Any
    of_reason: str
    of_state: dict | None
    context: Any
    playbook: str
    target_source: str
    market_bias: Any
    route: Any
    market_meta: dict

    def rank_key(self) -> tuple:
        """Najpierw jakość setupu, potem RR i jakość rynku; niższy tuple wygrywa."""
        return (
            -float(getattr(self.matched, "score", 0.0) or 0.0),
            -int(getattr(self.matched, "n_tools", 0) or 0),
            -min(float(self.rr), 10.0),
            float(self.market_meta.get("spread_bps", 9999) or 9999),
            int(self.market_meta.get("liquidity_rank", 9999) or 9999),
            self.symbol,
        )

    def summary(self, rank: int | None = None) -> dict:
        return {
            "symbol": self.symbol,
            "action": "candidate",
            "mode": SCAN_MODE,
            "direction": self.direction,
            "entry": self.entry,
            "sl": self.sl,
            "tp": self.tp,
            "rr": round(self.rr, 4),
            "score": float(getattr(self.matched, "score", 0.0) or 0.0),
            "n_tools": int(getattr(self.matched, "n_tools", 0) or 0),
            "candidate_rank": rank,
            "liquidity_rank": self.market_meta.get("liquidity_rank"),
            "spread_bps": self.market_meta.get("spread_bps"),
        }


def _s3():
    try:
        import boto3
        return boto3.client("s3", region_name="eu-central-1")
    except Exception:
        return None


def append_audit(record: dict) -> None:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    line = json.dumps(record, default=str) + "\n"
    s3 = _s3()
    if s3 is not None:
        key = f"{S3_PREFIX}/audit/{today}/trades.jsonl"
        try:
            try:
                r = s3.get_object(Bucket=S3_BUCKET, Key=key)
                existing = r["Body"].read().decode("utf-8")
            except Exception:
                existing = ""
            s3.put_object(
                Bucket=S3_BUCKET,
                Key=key,
                Body=(existing + line).encode("utf-8"),
                ContentType="application/x-ndjson",
            )
            return
        except Exception as e:
            print(f"[s3] audit fail: {e}")
    fpath = Path(__file__).parent / "reports" / "v6_1_weex_audit"
    fpath.mkdir(parents=True, exist_ok=True)
    with (fpath / f"{today}.jsonl").open("a", encoding="utf-8") as f:
        f.write(line)


def load_logic_state() -> dict:
    try:
        if STATE_PATH.exists():
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[state] load fail: {e}")
    return {"watch_audit": {}}


def save_logic_state(state: dict) -> None:
    try:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    except Exception as e:
        print(f"[state] save fail: {e}")


def should_audit_watch(symbol: str, direction: str, zone_center: float) -> bool:
    state = load_logic_state()
    key = f"{symbol}|{direction}|{round(zone_center, 4)}"
    now = datetime.now(timezone.utc).timestamp()
    last = float(state.get("watch_audit", {}).get(key, 0) or 0)
    if now - last < WATCH_AUDIT_COOLDOWN_SEC:
        return False
    state.setdefault("watch_audit", {})[key] = now
    save_logic_state(state)
    return True


def telegram_send(text: str) -> bool:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return False
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": text,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True,
            },
            timeout=10,
        )
        return r.status_code == 200
    except Exception:
        return False


def fmt_alert(symbol: str, direction: str, result, score: float, n_tools: int, sources: str, of_reason: str) -> str:
    arrow = "LONG" if direction == "LONG" else "SHORT"
    if result.success:
        return (
            f"*GATE-TRADER | EXEC*\n"
            f"*{symbol}* {arrow} filled\n"
            f"entry: `{result.entry_price:.6f}`\n"
            f"SL: `{result.sl_price:.6f}` | TP: `{result.tp_price:.6f}`\n"
            f"RR exec: `{float(getattr(result, 'actual_rr', 0.0)):.2f}` | risk: `${float(getattr(result, 'actual_risk_usd', 0.0)):.2f}`\n"
            f"contracts: `{result.contracts}` | margin: `${result.margin_used:.2f}`\n"
            f"notional: `${result.notional:.2f}` lev=`10x`\n"
            f"score: `{score:.2f}` tools=`{n_tools}`\n"
            f"sources: _{sources}_\n"
            f"OF: _{of_reason}_\n"
            f"order: `{result.entry_order_id}`"
        )
    return (
        f"*GATE-TRADER | REJECTED*\n"
        f"*{symbol}* {direction}\n"
        f"reason: `{result.error}`\n"
        f"OF: _{of_reason}_"
    )


def fetch_klines_weex(executor: WeexExecutor, symbol: str, tf: str, limit: int = 250) -> pd.DataFrame:
    pair = f"{symbol}/USDT:USDT"
    bars = executor.ex.fetch_ohlcv(pair, timeframe=tf, limit=limit)
    df = pd.DataFrame(bars, columns=["ts", "open", "high", "low", "close", "volume"])
    df["ts"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    return df


def build_confluence_map(df_1h_closed: pd.DataFrame, df_1d: pd.DataFrame, ts, ref_price: float) -> list:
    zones: list[dict] = []
    ob_zones = find_order_blocks(df_1h_closed)
    if len(ob_zones) > 0:
        ob_active = ob_zones[(ob_zones["ts_formed"] <= ts) & (~ob_zones["mitigated"])]
        for _, ob in ob_active.iterrows():
            zones.append({
                "top": ob["top"], "bottom": ob["bottom"], "source": ob["source"],
                "type": ob["type"], "strength": ob["strength"],
            })

    vwap_d_df = compute_anchored_vwap(df_1h_closed, "daily")
    vwap_w_df = compute_anchored_vwap(df_1h_closed, "weekly")
    zones.extend(vwap_zones_at_time(vwap_d_df, ts))
    wkly = vwap_zones_at_time(vwap_w_df, ts)
    for z in wkly:
        z["source"] = z["source"].replace("vwap_d", "vwap_w")
    zones.extend(wkly)
    zones.extend(htf_levels_at_time(df_1h_closed, df_1d, ts))
    zones.extend(fibo_zones_at_time(df_1h_closed, ts))
    zones.extend(vp_zones_at_time(df_1h_closed, ts))
    zones.extend(fvg_zones_at_time(df_1h_closed, ts))
    zones.extend(single_print_proxy_zones_at_time(df_1h_closed, ts))

    return score_confluence(
        zones,
        ref_price=ref_price,
        min_score=MIN_CONFLUENCE_SCORE,
        min_unique_tools=MIN_UNIQUE_TOOLS,
    )


def choose_zone_for_trigger(confluence: list, price: float, trigger: str, proximity: float) -> object | None:
    for cz in confluence:
        if abs(price - cz.center) / price > proximity:
            continue
        if trigger == "bull" and cz.type in ("bull", "neutral") and price <= cz.top * 1.001:
            return cz
        if trigger == "bear" and cz.type in ("bear", "neutral") and price >= cz.bottom * 0.999:
            return cz
    return None


def choose_stalk_zone(confluence: list, price: float) -> object | None:
    nearby = [
        cz for cz in confluence
        if cz.type in ("bull", "bear") and abs(price - cz.center) / price <= STALK_ZONE_PROXIMITY
    ]
    if not nearby:
        return None
    return sorted(nearby, key=lambda cz: (abs(price - cz.center) / price, -cz.score))[0]


def classify_playbook(direction: str, matched, context) -> str:
    sources = set(matched.sources)
    if "fvg" in sources or "single" in sources:
        return "PB2_FVG_SINGLE_PRINT_RETEST"
    if "vwap" in sources or "vp" in sources:
        return "PB3_VWAP_POC_RETEST"
    if context.value_migration in ("up", "down") and context.regime in ("bull_trend", "bear_trend", "transition"):
        return "PB1_MOMENTUM_RESISTANCE_FLIP"
    return "PB0_CONFLUENCE_LEGACY"


def setup_quality_gate(direction: str, matched, context, playbook: str) -> tuple[bool, str]:
    # 2026-07-12: gate obowiazuje WSZYSTKIE playbooki. Wczesniejszy early-return
    # "not_pb2" pozwolil PB3/PB4 wchodzic w srodku value (LINK short przy POC 10.07,
    # SOL longi z migration=down 11.07) — wszystkie 6 wejsc skonczylo na SL.
    if context is None:
        return True, "quality_ok:no_context"
    if playbook in ("PB2_FVG_SINGLE_PRINT_RETEST", "PB2_TREND_FVG_RETEST"):
        if matched.score < V62_PB2_MIN_SCORE or matched.n_tools < V62_PB2_MIN_TOOLS:
            return False, f"quality_blocks_pb2_weak: score={matched.score:.2f} tools={matched.n_tools} min_score={V62_PB2_MIN_SCORE:.2f} min_tools={V62_PB2_MIN_TOOLS}"

    migration = context.value_migration
    location = context.price_location
    regime = context.regime

    # Zakaz wejsc przy samym POC/VWAP — rotacje gra sie od krawedzi, nie ze srodka.
    price = getattr(context, "price", None)
    if location == "inside_value" and price:
        for ref_name in ("poc", "vwap"):
            ref = getattr(context, ref_name, None)
            if ref and abs(price - ref) / price < V62_MID_VALUE_BUFFER_PCT:
                return False, (
                    f"quality_blocks_entry_at_{ref_name}: |{price:.6g}-{ref:.6g}|/{price:.6g} "
                    f"< {V62_MID_VALUE_BUFFER_PCT:.3%} ({context.reason})"
                )
    if direction == "LONG":
        if regime == "transition" and migration == "down":
            return False, f"quality_blocks_long_transition_down: {context.reason}"
        if regime == "balance" and location == "inside_value" and migration in ("flat", "up"):
            return False, f"quality_blocks_long_mid_value_chop: {context.reason}"
        if location == "above_value" and migration != "up":
            return False, f"quality_blocks_long_premium_without_up_migration: {context.reason}"
    if direction == "SHORT":
        if regime == "transition" and migration == "up":
            return False, f"quality_blocks_short_transition_up: {context.reason}"
        if regime == "balance" and location == "inside_value" and migration in ("flat", "down"):
            return False, f"quality_blocks_short_mid_value_chop: {context.reason}"
        if location == "below_value" and migration != "down":
            return False, f"quality_blocks_short_discount_without_down_migration: {context.reason}"
    return True, f"quality_ok: {context.reason}"


def v63_filter_gate(direction: str, matched, context, market_bias) -> tuple[bool, str]:
    """v6.3 data-driven filters (backtest 455 trades, 2026-06-30).

    Blocks the three lowest-expectancy buckets found in historical analysis:
      F1 counter-trend (vs 1D), F2 below_value location, F4 (optional) missing Order Block.
    All toggleable via env (V63_* flags). Returns (allow, reason).
    """
    if not V63_FILTER_GATE:
        return True, "v63_off"
    mb = market_bias.to_dict() if market_bias is not None else {}
    ctx = context.to_dict() if context is not None else {}
    if V63_TREND_GATE:
        t1d = mb.get("trend_1d")
        if direction == "LONG" and t1d == "down":
            return False, "v63_block_long_counter_downtrend"
        if direction == "SHORT" and t1d == "up":
            return False, "v63_block_short_counter_uptrend"
    if V63_BLOCK_BELOW_VALUE and ctx.get("price_location") == "below_value":
        return False, f"v63_block_below_value_{direction.lower()}"
    if V63_REQUIRE_OB and "order" not in set(getattr(matched, "sources", []) or []):
        return False, "v63_require_order_block"
    return True, "v63_ok"


def _balance_target_cap(direction: str, context) -> float | None:
    """W reżimie balance realistyczny zasięg to krawędź value area, nie odległe strefy.

    2026-07-12: wszystkie 6 SL z 10-11.07 miało targety 3.5-4.2% od wejścia w balance —
    cena rotowała swoje 0.5-1%, TP nigdy nie było w zasięgu, SL zbierał szum.
    """
    if context is None or getattr(context, "regime", "") != "balance":
        return None
    if direction == "LONG":
        vah = getattr(context, "vah", None)
        return vah * 1.002 if vah else None
    val = getattr(context, "val", None)
    return val * 0.998 if val else None


def build_trade_plan(direction: str, entry: float, atr: float, matched, confluence: list, context=None, playbook: str = "") -> tuple[float, float, float, float, str] | None:
    # 2026-07-12: rr_fallback ZBANOWANY dla wszystkich playbookow — target z czystej
    # matematyki 3R bez struktury po drodze dal 2/6 wejsc 10-11.07, oba SL.
    sl_buffer = atr * 0.5
    if direction == "LONG":
        sl = matched.bottom - sl_buffer
        risk = entry - sl
        if risk <= 0:
            return None
        auction_cands = auction_target_candidates(direction, entry, context) if context is not None else []
        tp_cands = [c for c in confluence if c.type in ("bear", "neutral") and c.center > entry]
        raw_targets = [(f"auction_{name}", level) for name, level in auction_cands]
        raw_targets.extend([(f"zone_{c.type}", c.bottom) for c in tp_cands])
        cap = _balance_target_cap(direction, context)
        if cap is not None:
            raw_targets = [(name, level) for name, level in raw_targets if level <= cap]
        valid_targets = [(name, level) for name, level in raw_targets if (level - entry) / risk >= MIN_RR]
        if not valid_targets:
            return None
        target_name, tp = sorted(valid_targets, key=lambda x: x[1])[0]
        rr = (tp - entry) / risk
        if rr < MIN_RR:
            return None
        return entry, sl, tp, rr, target_name

    sl = matched.top + sl_buffer
    risk = sl - entry
    if risk <= 0:
        return None
    auction_cands = auction_target_candidates(direction, entry, context) if context is not None else []
    tp_cands = [c for c in confluence if c.type in ("bull", "neutral") and c.center < entry]
    raw_targets = [(f"auction_{name}", level) for name, level in auction_cands]
    raw_targets.extend([(f"zone_{c.type}", c.top) for c in tp_cands])
    cap = _balance_target_cap(direction, context)
    if cap is not None:
        raw_targets = [(name, level) for name, level in raw_targets if level >= cap]
    valid_targets = [(name, level) for name, level in raw_targets if (entry - level) / risk >= MIN_RR]
    if not valid_targets:
        return None
    target_name, tp = sorted(valid_targets, key=lambda x: x[1], reverse=True)[0]
    rr = (entry - tp) / risk
    if rr < MIN_RR:
        return None
    return entry, sl, tp, rr, target_name


def execute_plan(symbol: str, direction: str, entry: float, sl: float, tp: float, rr: float, matched, of_reason: str, of_state: dict | None, executor: WeexExecutor, context=None, playbook: str = "", target_source: str = "", market_bias=None, route=None) -> dict:
    pair = f"{symbol}/USDT:USDT"
    is_new_idea, idea_key = register_trade_idea(IDEA_STATE_PATH, symbol, direction, matched.center, V62_IDEA_TTL_HOURS)
    if not is_new_idea:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "mode": SCAN_MODE,
            "execution_mode": EXECUTION_MODE,
            "symbol": symbol,
            "direction": direction,
            "action": "same_idea_update",
            "idea_key": idea_key,
            "entry_planned": entry,
            "sl": sl,
            "tp": tp,
            "rr": rr,
            "score": matched.score,
            "n_tools": matched.n_tools,
            "sources": ",".join(matched.sources),
            "playbook": playbook,
            "target_source": target_source,
            "auction_context": context.to_dict() if context is not None else None,
            "market_bias": market_bias.to_dict() if market_bias is not None else None,
            "route": route.to_dict() if route is not None else None,
            "of_reason": of_reason,
        }
        append_audit(record)
        return {
            "symbol": symbol,
            "action": "same_idea_update",
            "mode": SCAN_MODE,
            "direction": direction,
            "idea_key": idea_key,
            "of_reason": of_reason,
        }
    if EXECUTION_MODE in ("paper", "alert", "dry-run", "dryrun"):
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "mode": SCAN_MODE,
            "execution_mode": EXECUTION_MODE,
            "symbol": symbol,
            "direction": direction,
            "action": "paper_signal",
            "entry_planned": entry,
            "sl": sl,
            "tp": tp,
            "rr": rr,
            "score": matched.score,
            "n_tools": matched.n_tools,
            "sources": ",".join(matched.sources),
            "playbook": playbook,
            "target_source": target_source,
            "auction_context": context.to_dict() if context is not None else None,
            "market_bias": market_bias.to_dict() if market_bias is not None else None,
            "route": route.to_dict() if route is not None else None,
            "idea_key": idea_key,
            "of_reason": of_reason,
            "of_state_summary": {
                "cvd_5m": of_state.get("of_5m", {}).get("cvd") if of_state else None,
                "cvd_ratio_5m": of_state.get("of_5m", {}).get("cvd_ratio") if of_state else None,
                "taker_buy_5m": of_state.get("of_5m", {}).get("taker_buy_ratio") if of_state else None,
                "whale_net_5m": of_state.get("of_5m", {}).get("whale_net") if of_state else None,
                "whale_net_ratio_5m": of_state.get("of_5m", {}).get("whale_net_ratio") if of_state else None,
                "absorption_5m": of_state.get("absorption_score_5m") if of_state else None,
                "aggressive_60s": of_state.get("aggressive_flow_ratio_60s") if of_state else None,
                "freshness_sec": of_state.get("freshness_sec") if of_state else None,
            },
            "result": {"success": False, "paper": True, "error": "paper_mode_no_order"},
        }
        record["paper_signal_id"] = record_paper_signal(PAPER_OUTCOME_STATE_PATH, record)
        append_audit(record)
        telegram_send(
            f"*GATE-TRADER | PAPER SIGNAL*\n"
            f"*{symbol}* {direction}\n"
            f"entry: `{entry:.6f}`\n"
            f"SL: `{sl:.6f}` | TP: `{tp:.6f}`\n"
            f"RR: `{rr:.2f}` score: `{matched.score:.2f}` tools=`{matched.n_tools}`\n"
            f"playbook: `{playbook}` target: `{target_source}`\n"
            f"context: _{context.reason if context is not None else 'na'}_\n"
            f"bias: _{market_bias.reason if market_bias is not None else 'na'}_\n"
            f"route: _{route.reason if route is not None else 'na'}_\n"
            f"sources: _{','.join(matched.sources)}_\n"
            f"OF: _{of_reason}_\n"
            f"mode: `paper - no order sent`"
        )
        return {
            "symbol": symbol,
            "action": "paper_signal",
            "mode": SCAN_MODE,
            "direction": direction,
            "entry_id": "paper",
            "error": "paper_mode_no_order",
            "of_reason": of_reason,
        }
    execution_kwargs = {"planned_entry": entry, "min_rr": MIN_RR} if V61_VENUE == "gate" else {}
    if direction == "LONG":
        result = executor.place_long(pair, sl, tp, **execution_kwargs)
    else:
        result = executor.place_short(pair, sl, tp, **execution_kwargs)

    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "mode": SCAN_MODE,
        "execution_mode": EXECUTION_MODE,
        "symbol": symbol,
        "direction": direction,
        "entry_planned": entry,
        "sl": sl,
        "tp": tp,
        "rr": rr,
        "score": matched.score,
        "n_tools": matched.n_tools,
        "sources": ",".join(matched.sources),
        "playbook": playbook,
        "target_source": target_source,
        "auction_context": context.to_dict() if context is not None else None,
        "market_bias": market_bias.to_dict() if market_bias is not None else None,
        "route": route.to_dict() if route is not None else None,
        "idea_key": idea_key,
        "of_reason": of_reason,
        "of_state_summary": {
            "cvd_5m": of_state.get("of_5m", {}).get("cvd") if of_state else None,
            "cvd_ratio_5m": of_state.get("of_5m", {}).get("cvd_ratio") if of_state else None,
            "taker_buy_5m": of_state.get("of_5m", {}).get("taker_buy_ratio") if of_state else None,
            "whale_net_5m": of_state.get("of_5m", {}).get("whale_net") if of_state else None,
            "whale_net_ratio_5m": of_state.get("of_5m", {}).get("whale_net_ratio") if of_state else None,
            "absorption_5m": of_state.get("absorption_score_5m") if of_state else None,
            "aggressive_60s": of_state.get("aggressive_flow_ratio_60s") if of_state else None,
            "freshness_sec": of_state.get("freshness_sec") if of_state else None,
        },
        "result": asdict(result),
    }
    record["action"] = "executed" if result.success else "rejected"
    append_audit(record)
    telegram_send(fmt_alert(symbol, direction, result, matched.score, matched.n_tools, ",".join(matched.sources), of_reason))

    return {
        "symbol": symbol,
        "action": "executed" if result.success else "rejected",
        "mode": SCAN_MODE,
        "direction": direction,
        "entry_id": result.entry_order_id,
        "error": result.error,
        "of_reason": of_reason,
    }


def evaluate_symbol_hourly(symbol: str, executor: WeexExecutor) -> dict:
    df_1h = fetch_klines_weex(executor, symbol, "1h", limit=400)
    df_1d = fetch_klines_weex(executor, symbol, "1d", limit=200)
    df_1h_closed = df_1h.iloc[:-1].reset_index(drop=True) if len(df_1h) > 1 else df_1h.copy()
    for update in update_paper_outcomes(PAPER_OUTCOME_STATE_PATH, symbol, df_1h_closed):
        append_audit({"ts": datetime.now(timezone.utc).isoformat(), "mode": "hourly", **update})
    if len(df_1h_closed) < 50:
        return {"symbol": symbol, "action": "skip", "reason": "insufficient bars"}

    bar = df_1h_closed.iloc[-1]
    ts = bar["ts"]
    close = float(bar["close"])
    atr_series = _atr(df_1h_closed)
    atr = atr_series.iloc[-1]
    if pd.isna(atr) or atr <= 0:
        return {"symbol": symbol, "action": "skip", "reason": "no atr"}

    trigger = find_trigger(df_1h_closed, len(df_1h_closed) - 1, atr_series)
    if trigger is None:
        return {"symbol": symbol, "action": "skip", "reason": "no trigger"}

    confluence = build_confluence_map(df_1h_closed, df_1d, ts, close)
    if not confluence:
        return {"symbol": symbol, "action": "skip", "reason": "no confluence"}

    matched = choose_zone_for_trigger(confluence, close, trigger, IN_ZONE_PROXIMITY * 3)
    if matched is None:
        return {"symbol": symbol, "action": "skip", "reason": "no zone match"}

    direction = "LONG" if trigger == "bull" else "SHORT"
    context = build_auction_context(df_1h_closed, close)
    market_bias = build_market_bias(df_1h_closed, df_1d, context)
    if V62_AUCTION_GATE:
        ctx_allow, ctx_reason = auction_gate(direction, context)
        if not ctx_allow:
            append_audit({
                "ts": ts.isoformat(),
                "mode": "hourly",
                "symbol": symbol,
                "direction": direction,
                "action": "skip_auction_gate",
                "reason": ctx_reason,
                "score": matched.score,
                "n_tools": matched.n_tools,
                "sources": ",".join(matched.sources),
                "auction_context": context.to_dict(),
                "market_bias": market_bias.to_dict(),
            })
            return {"symbol": symbol, "action": "skip", "mode": "hourly", "reason": ctx_reason}
    of_state = load_of_state(symbol)
    route = route_playbook(direction, matched, context, market_bias, of_state, trigger)
    playbook = route.playbook
    if not route.allowed:
        append_audit({
            "ts": ts.isoformat(), "mode": "hourly", "symbol": symbol, "direction": direction,
            "action": "skip_playbook_router", "reason": route.reason, "price": close,
            "zone": {"top": matched.top, "bottom": matched.bottom, "type": matched.type},
            "score": matched.score, "n_tools": matched.n_tools, "sources": ",".join(matched.sources),
            "playbook": playbook, "auction_context": context.to_dict(),
            "market_bias": market_bias.to_dict(), "route": route.to_dict(),
        })
        return {"symbol": symbol, "action": "skip", "mode": "hourly", "reason": route.reason}
    quality_allow, quality_reason = setup_quality_gate(direction, matched, context, playbook)
    if not quality_allow:
        append_audit({
            "ts": ts.isoformat(), "mode": "hourly", "symbol": symbol, "direction": direction,
            "action": "skip_quality_gate", "reason": quality_reason, "price": close,
            "zone": {"top": matched.top, "bottom": matched.bottom, "type": matched.type},
            "score": matched.score, "n_tools": matched.n_tools, "sources": ",".join(matched.sources),
            "playbook": playbook, "auction_context": context.to_dict(),
            "market_bias": market_bias.to_dict(), "route": route.to_dict(),
        })
        return {"symbol": symbol, "action": "skip", "mode": "hourly", "reason": quality_reason}

    of_allow, of_reason = of_gate(of_state, direction, matched.score)
    if not of_allow:
        append_audit({
            "ts": ts.isoformat(),
            "mode": "hourly",
            "symbol": symbol,
            "direction": direction,
            "action": "skip_of_gate",
            "reason": of_reason,
            "score": matched.score,
            "n_tools": matched.n_tools,
            "sources": ",".join(matched.sources),
            "of_state": of_state if of_state else None,
        })
        return {"symbol": symbol, "action": "skip", "mode": "hourly", "reason": f"of_gate: {of_reason}", "of_reason": of_reason}

    v63_allow, v63_reason = v63_filter_gate(direction, matched, context, market_bias)
    if not v63_allow:
        append_audit({
            "ts": ts.isoformat(), "mode": "hourly", "symbol": symbol, "direction": direction,
            "action": "skip_v63_filter", "reason": v63_reason, "price": close,
            "zone": {"top": matched.top, "bottom": matched.bottom, "type": matched.type},
            "score": matched.score, "n_tools": matched.n_tools, "sources": ",".join(matched.sources),
            "playbook": playbook, "auction_context": context.to_dict(),
            "market_bias": market_bias.to_dict(), "route": route.to_dict(),
        })
        return {"symbol": symbol, "action": "skip", "mode": "hourly", "reason": v63_reason}

    plan = build_trade_plan(direction, close, atr, matched, confluence, context, playbook)
    if plan is None:
        plan_reason = "no_structural_target_at_min_rr"
        append_audit({
            "ts": ts.isoformat(), "mode": "hourly", "symbol": symbol, "direction": direction,
            "action": "skip_trade_plan", "reason": plan_reason, "price": close,
            "score": matched.score, "n_tools": matched.n_tools, "sources": ",".join(matched.sources),
            "playbook": playbook, "auction_context": context.to_dict(),
            "market_bias": market_bias.to_dict(), "route": route.to_dict(),
        })
        return {"symbol": symbol, "action": "skip", "mode": "hourly", "reason": plan_reason}
    entry, sl, tp, rr, target_source = plan
    return execute_plan(symbol, direction, entry, sl, tp, rr, matched, of_reason, of_state, executor, context, playbook, target_source, market_bias, route)


def evaluate_symbol_stalk(
    symbol: str,
    executor: WeexExecutor,
    *,
    defer_execution: bool = False,
    market_meta: dict | None = None,
) -> dict | PreparedTrade:
    market_meta = market_meta or {}
    df_1h = fetch_klines_weex(executor, symbol, "1h", limit=400)
    df_1d = fetch_klines_weex(executor, symbol, "1d", limit=200)
    df_ltf = fetch_klines_weex(executor, symbol, STALK_TF, limit=160)

    df_1h_closed = df_1h.iloc[:-1].reset_index(drop=True) if len(df_1h) > 1 else df_1h.copy()
    df_ltf_closed = df_ltf.iloc[:-1].reset_index(drop=True) if len(df_ltf) > 1 else df_ltf.copy()
    for update in update_paper_outcomes(PAPER_OUTCOME_STATE_PATH, symbol, df_ltf_closed):
        append_audit({"ts": datetime.now(timezone.utc).isoformat(), "mode": "stalk", **update})
    if len(df_1h_closed) < 50 or len(df_ltf_closed) < 30:
        return {"symbol": symbol, "action": "skip", "mode": "stalk", "reason": "insufficient bars"}

    htf_bar = df_1h_closed.iloc[-1]
    ts = htf_bar["ts"]
    ltf_bar = df_ltf_closed.iloc[-1]
    entry = float(ltf_bar["close"])
    atr_1h = _atr(df_1h_closed)
    atr = atr_1h.iloc[-1]
    if pd.isna(atr) or atr <= 0:
        return {"symbol": symbol, "action": "skip", "mode": "stalk", "reason": "no atr"}

    confluence = build_confluence_map(df_1h_closed, df_1d, ts, entry)
    if not confluence:
        return {"symbol": symbol, "action": "skip", "mode": "stalk", "reason": "no confluence"}

    matched = choose_stalk_zone(confluence, entry)
    if matched is None:
        return {"symbol": symbol, "action": "skip", "mode": "stalk", "reason": "not near active zone"}

    wanted_trigger = "bull" if matched.type == "bull" else "bear"
    direction = "LONG" if wanted_trigger == "bull" else "SHORT"
    context = build_auction_context(df_1h_closed, entry)
    market_bias = build_market_bias(df_1h_closed, df_1d, context)
    if V62_AUCTION_GATE:
        ctx_allow, ctx_reason = auction_gate(direction, context)
        if not ctx_allow:
            append_audit({
                "ts": datetime.now(timezone.utc).isoformat(),
                "mode": "stalk",
                "symbol": symbol,
                "direction": direction,
                "action": "skip_auction_gate",
                "reason": ctx_reason,
                "price": entry,
                "zone": {"top": matched.top, "bottom": matched.bottom, "type": matched.type},
                "score": matched.score,
                "n_tools": matched.n_tools,
                "sources": ",".join(matched.sources),
                "auction_context": context.to_dict(),
                "market_bias": market_bias.to_dict(),
            })
            return {"symbol": symbol, "action": "skip", "mode": "stalk", "reason": ctx_reason}

    atr_ltf = _atr(df_ltf_closed)
    trigger = find_trigger(df_ltf_closed, len(df_ltf_closed) - 1, atr_ltf)
    if trigger != wanted_trigger:
        if should_audit_watch(symbol, direction, matched.center):
            append_audit({
                "ts": datetime.now(timezone.utc).isoformat(),
                "mode": "stalk",
                "symbol": symbol,
                "direction": direction,
                "action": "watch",
                "reason": f"near_zone_waiting_for_{STALK_TF}_trigger",
                "price": entry,
                "zone": {"top": matched.top, "bottom": matched.bottom, "type": matched.type},
                "distance_pct": round(abs(entry - matched.center) / entry * 100, 3),
                "score": matched.score,
                "n_tools": matched.n_tools,
                "sources": ",".join(matched.sources),
                "auction_context": context.to_dict(),
                "market_bias": market_bias.to_dict(),
            })
        return {
            "symbol": symbol, "action": "watch", "mode": "stalk",
            "direction": direction, "reason": f"waiting for {STALK_TF} trigger",
            "needs_orderflow": True,
        }

    of_state = load_of_state(symbol)
    route = route_playbook(direction, matched, context, market_bias, of_state, trigger)
    playbook = route.playbook
    if not route.allowed:
        append_audit({
            "ts": datetime.now(timezone.utc).isoformat(), "mode": "stalk", "symbol": symbol, "direction": direction,
            "action": "skip_playbook_router", "reason": route.reason, "price": entry,
            "zone": {"top": matched.top, "bottom": matched.bottom, "type": matched.type},
            "score": matched.score, "n_tools": matched.n_tools, "sources": ",".join(matched.sources),
            "playbook": playbook, "auction_context": context.to_dict(),
            "market_bias": market_bias.to_dict(), "route": route.to_dict(),
        })
        return {
            "symbol": symbol, "action": "skip", "mode": "stalk",
            "reason": route.reason, "needs_orderflow": True,
        }
    quality_allow, quality_reason = setup_quality_gate(direction, matched, context, playbook)
    if not quality_allow:
        append_audit({
            "ts": datetime.now(timezone.utc).isoformat(), "mode": "stalk", "symbol": symbol, "direction": direction,
            "action": "skip_quality_gate", "reason": quality_reason, "price": entry,
            "zone": {"top": matched.top, "bottom": matched.bottom, "type": matched.type},
            "score": matched.score, "n_tools": matched.n_tools, "sources": ",".join(matched.sources),
            "playbook": playbook, "auction_context": context.to_dict(),
            "market_bias": market_bias.to_dict(), "route": route.to_dict(),
        })
        return {"symbol": symbol, "action": "skip", "mode": "stalk", "reason": quality_reason}
    of_allow, of_reason = of_gate(of_state, direction, matched.score)
    if not of_allow:
        append_audit({
            "ts": datetime.now(timezone.utc).isoformat(),
            "mode": "stalk",
            "symbol": symbol,
            "direction": direction,
            "action": "skip_of_gate",
            "reason": of_reason,
            "score": matched.score,
            "n_tools": matched.n_tools,
            "sources": ",".join(matched.sources),
            "of_state": of_state if of_state else None,
        })
        return {
            "symbol": symbol, "action": "skip", "mode": "stalk",
            "reason": f"of_gate: {of_reason}", "of_reason": of_reason,
            "needs_orderflow": True,
        }

    v63_allow, v63_reason = v63_filter_gate(direction, matched, context, market_bias)
    if not v63_allow:
        append_audit({
            "ts": datetime.now(timezone.utc).isoformat(), "mode": "stalk", "symbol": symbol, "direction": direction,
            "action": "skip_v63_filter", "reason": v63_reason, "price": entry,
            "zone": {"top": matched.top, "bottom": matched.bottom, "type": matched.type},
            "score": matched.score, "n_tools": matched.n_tools, "sources": ",".join(matched.sources),
            "playbook": playbook, "auction_context": context.to_dict(),
            "market_bias": market_bias.to_dict(), "route": route.to_dict(),
        })
        return {"symbol": symbol, "action": "skip", "mode": "stalk", "reason": v63_reason}

    plan = build_trade_plan(direction, entry, atr, matched, confluence, context, playbook)
    if plan is None:
        plan_reason = "no_structural_target_at_min_rr"
        append_audit({
            "ts": datetime.now(timezone.utc).isoformat(), "mode": "stalk", "symbol": symbol, "direction": direction,
            "action": "skip_trade_plan", "reason": plan_reason, "price": entry,
            "score": matched.score, "n_tools": matched.n_tools, "sources": ",".join(matched.sources),
            "playbook": playbook, "auction_context": context.to_dict(),
            "market_bias": market_bias.to_dict(), "route": route.to_dict(),
        })
        return {"symbol": symbol, "action": "skip", "mode": "stalk", "reason": plan_reason}
    entry, sl, tp, rr, target_source = plan
    if defer_execution:
        return PreparedTrade(
            symbol=symbol,
            direction=direction,
            entry=entry,
            sl=sl,
            tp=tp,
            rr=rr,
            matched=matched,
            of_reason=of_reason,
            of_state=of_state,
            context=context,
            playbook=playbook,
            target_source=target_source,
            market_bias=market_bias,
            route=route,
            market_meta=market_meta,
        )
    return execute_plan(symbol, direction, entry, sl, tp, rr, matched, of_reason, of_state, executor, context, playbook, target_source, market_bias, route)


def market_killswitch(executor) -> tuple[str | None, str]:
    """Blokuje wejscia przeciw gwaltownemu ruchowi BTC (rynek-wide risk-off).

    Zwraca (kierunek_do_zablokowania | None, powod). LONG blokowany przy dumpie
    BTC (-1.5% 1h lub -3% 4h na zamknietych swiecach), SHORT symetrycznie przy pumpie.
    """
    try:
        bars = executor.ex.fetch_ohlcv("BTC/USDT:USDT", timeframe="1h", limit=6)
        closes = [float(b[4]) for b in bars][:-1]  # ostatnia swieca biezaca — odrzucamy
        if len(closes) < 5:
            return None, "killswitch_insufficient_bars"
        chg_1h = (closes[-1] - closes[-2]) / closes[-2] * 100
        chg_4h = (closes[-1] - closes[-5]) / closes[-5] * 100
    except Exception as e:
        return None, f"killswitch_data_unavailable: {e}"
    if chg_1h <= -V61_KILLSWITCH_1H_PCT or chg_4h <= -V61_KILLSWITCH_4H_PCT:
        return "LONG", f"btc_dump: 1h={chg_1h:.2f}% 4h={chg_4h:.2f}%"
    if chg_1h >= V61_KILLSWITCH_1H_PCT or chg_4h >= V61_KILLSWITCH_4H_PCT:
        return "SHORT", f"btc_pump: 1h={chg_1h:.2f}% 4h={chg_4h:.2f}%"
    return None, f"killswitch_clear: 1h={chg_1h:.2f}% 4h={chg_4h:.2f}%"


def execute_prepared(candidate: PreparedTrade, executor, rank: int) -> dict:
    """Wykonuje kandydatów po rankingu; guard precheck nie zużywa dedupe idea."""
    pair = f"{candidate.symbol}/USDT:USDT"
    append_audit({
        "ts": datetime.now(timezone.utc).isoformat(),
        "mode": SCAN_MODE,
        "execution_mode": EXECUTION_MODE,
        "symbol": candidate.symbol,
        "direction": candidate.direction,
        "action": "candidate_ranked",
        "candidate_rank": rank,
        "score": candidate.matched.score,
        "n_tools": candidate.matched.n_tools,
        "rr": candidate.rr,
        "liquidity_rank": candidate.market_meta.get("liquidity_rank"),
        "spread_bps": candidate.market_meta.get("spread_bps"),
    })

    if EXECUTION_MODE == "real" and V61_VENUE == "gate":
        try:
            allowed, reason = executor.guards_ok(pair, candidate.direction.lower())
        except Exception as exc:
            allowed, reason = False, f"guard_precheck_error:{type(exc).__name__}"
        if not allowed:
            record = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "mode": SCAN_MODE,
                "execution_mode": EXECUTION_MODE,
                "symbol": candidate.symbol,
                "direction": candidate.direction,
                "action": "candidate_deferred_guard",
                "candidate_rank": rank,
                "reason": reason,
            }
            append_audit(record)
            return {
                "symbol": candidate.symbol,
                "action": "deferred",
                "mode": SCAN_MODE,
                "direction": candidate.direction,
                "candidate_rank": rank,
                "reason": reason,
            }

    result = execute_plan(
        candidate.symbol,
        candidate.direction,
        candidate.entry,
        candidate.sl,
        candidate.tp,
        candidate.rr,
        candidate.matched,
        candidate.of_reason,
        candidate.of_state,
        executor,
        candidate.context,
        candidate.playbook,
        candidate.target_source,
        candidate.market_bias,
        candidate.route,
    )
    result["candidate_rank"] = rank
    return result


def run_once() -> dict:
    if EXECUTION_MODE == "real" and V61_VENUE == "gate":
        from v6_zones.gate_executor import GateV61Executor
        executor = GateV61Executor(
            risk_per_trade=V61_REAL_RISK_USD, leverage=10,
            max_open=V61_REAL_MAX_OPEN, max_daily_dd=V61_REAL_MAX_DD,
            # 2026-07-12 (Daniel): limity OSOBNE per system — licz tylko nogi
            # gate-tradera i jego wlasny dzienny PnL, nie cale konto
            count_mode="managed_legs", pnl_mode="system_state",
        )
        venue = "gate"
    else:
        executor = WeexExecutor()
        venue = "weex"
    if not executor.api_key:
        msg = f"{venue} keys not loaded - skip run"
        print(msg)
        telegram_send(f"`v6.1-{venue}`: {msg}")
        return {"error": "no api key"}

    management_events = []
    if EXECUTION_MODE == "real" and venue == "gate":
        try:
            management_events = executor.manage_open_legs()
            for event in management_events:
                append_audit({
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "mode": SCAN_MODE,
                    "execution_mode": EXECUTION_MODE,
                    **event,
                })
                if event.get("action") == "position_break_even":
                    telegram_send(
                        f"*GATE-TRADER | BREAK-EVEN*\n"
                        f"*{event.get('symbol')}* {event.get('side', '').upper()}\n"
                        f"SL moved to entry: `{float(event.get('entry', 0)):.6f}`"
                    )
        except Exception as e:
            append_audit({
                "ts": datetime.now(timezone.utc).isoformat(),
                "mode": SCAN_MODE,
                "execution_mode": EXECUTION_MODE,
                "action": "position_manager_error",
                "reason": str(e),
            })

    dynamic_gate = EXECUTION_MODE == "real" and venue == "gate"
    if dynamic_gate:
        universe, universe_status = resolve_universe(executor.ex, UNIVERSE_POLICY, UNIVERSE_STATE_PATH)
    else:
        universe = [
            {"symbol": symbol, "pair": f"{symbol}/USDT:USDT", "contract": f"{symbol}_USDT", "liquidity_rank": rank}
            for rank, symbol in enumerate(LEGACY_WEEX_SYMBOLS, start=1)
        ]
        universe_status = {"source": "legacy_weex", "age_sec": 0, "error": ""}

    if universe_status.get("source") in ("stale_cache", "legacy_fallback"):
        append_audit({
            "ts": datetime.now(timezone.utc).isoformat(),
            "mode": SCAN_MODE,
            "execution_mode": EXECUTION_MODE,
            "action": "universe_fallback",
            "reason": universe_status.get("error", ""),
            "source": universe_status.get("source"),
        })

    summaries: list[dict] = []
    prepared: list[PreparedTrade] = []
    orderflow_symbols: set[str] = set()
    for market_meta in universe:
        sym = str(market_meta.get("symbol") or "").upper()
        if not sym:
            continue
        try:
            if SCAN_MODE == "stalk":
                s = evaluate_symbol_stalk(
                    sym,
                    executor,
                    defer_execution=dynamic_gate,
                    market_meta=market_meta,
                )
            else:
                s = evaluate_symbol_hourly(sym, executor)
        except Exception as e:
            import traceback
            traceback.print_exc()
            s = {"symbol": sym, "action": "error", "mode": SCAN_MODE, "error": str(e)}
        if isinstance(s, PreparedTrade):
            prepared.append(s)
            orderflow_symbols.add(sym)
        else:
            if s.get("needs_orderflow"):
                orderflow_symbols.add(sym)
            summaries.append(s)

    orderflow_watch: list[dict] = []
    if dynamic_gate:
        try:
            orderflow_watch = update_orderflow_watch(
                UNIVERSE_STATE_PATH,
                orderflow_symbols,
                UNIVERSE_POLICY,
            )
        except Exception as exc:
            append_audit({
                "ts": datetime.now(timezone.utc).isoformat(),
                "mode": SCAN_MODE,
                "execution_mode": EXECUTION_MODE,
                "action": "orderflow_watch_update_error",
                "reason": type(exc).__name__,
            })

    prepared.sort(key=lambda candidate: candidate.rank_key())

    if prepared and V61_KILLSWITCH:
        blocked_direction, ks_reason = market_killswitch(executor)
        if blocked_direction:
            surviving: list[PreparedTrade] = []
            for candidate in prepared:
                if candidate.direction == blocked_direction:
                    append_audit({
                        "ts": datetime.now(timezone.utc).isoformat(),
                        "mode": SCAN_MODE,
                        "execution_mode": EXECUTION_MODE,
                        "symbol": candidate.symbol,
                        "direction": candidate.direction,
                        "action": "skip_market_killswitch",
                        "reason": ks_reason,
                        "score": candidate.matched.score,
                    })
                    summaries.append({
                        "symbol": candidate.symbol, "action": "skip", "mode": SCAN_MODE,
                        "direction": candidate.direction, "reason": f"market_killswitch: {ks_reason}",
                    })
                else:
                    surviving.append(candidate)
            prepared = surviving

    ranked_candidates = [candidate.summary(rank) for rank, candidate in enumerate(prepared, start=1)]
    for rank, candidate in enumerate(prepared, start=1):
        summaries.append(execute_prepared(candidate, executor, rank))

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": SCAN_MODE,
        "position_management": management_events,
        "universe": {
            **universe_status,
            "selected_count": len(universe),
            "symbols": [row.get("symbol") for row in universe],
            "orderflow_watch": [row.get("symbol") for row in orderflow_watch],
        },
        "ranked_candidates": ranked_candidates,
        "results": summaries,
    }


if __name__ == "__main__":
    print(json.dumps(run_once(), indent=2))
