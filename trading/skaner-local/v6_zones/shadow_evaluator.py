"""shadow_evaluator.py — SHADOW-LOG 3 silników (A/B/C) dla Sweep & Reclaim v1.1.

STATUS: SHADOW — loguje sygnały i skipy BEZ egzekucji. Zero zleceń, zero dotykania
executora, zero ryzyka kapitału. Świadomie NIEZALEŻNY od real_trader_weex.py (żywy
real-money gate-trader) — własny fetch (ccxt gateio PUBLIC, bez kluczy), własny timer.

Silniki (spec: trading/dane/strategie/2026-07-06_fable5_sweep_reclaim_projekt.md):
  A = SWEEP & RECLAIM (OF-first)     §9.2
  B = TREND IGNITION RUNNER          §9.3
  C = ENSEMBLE BREAKOUT (crowding)   §16

Zasada shadow (§9.4): BEZ short-circuit — liczymy WSZYSTKIE warunki każdego silnika,
zapisujemy `first_fail` + surowe wartości `raw`. Progi rekalibruje się offline z JSONL.

Log: /opt/scanner/state/shadow/shadow_YYYYMMDD.jsonl
     (heartbeat|skip|signal|resolution)
Paper tracker: deduplikacja po signal_key + wirtualne SL/TP/trailing + MFE/MAE.

Uruchomienie (timer oneshot, np. co 3 min jak gate-trader):
    python3.11 -m v6_zones.shadow_evaluator
Env:
    SHADOW_STATE_DIR (default /opt/scanner/state/shadow)
    CROWDING_STATE_DIR (dziedziczone przez crowding_poller.read_crowding)
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from v6_zones.shadow_paper_tracker import (
    bootstrap_from_logs,
    mark_resolutions_logged,
    register_signal,
    resolve_symbol,
    write_report,
)

# 2026-08-03: uniwersum z ENV (CSV). Do 03.08 bylo zahardkodowane ["SOL","AVAX"], przez co
# CALY system shadow — paper I real — widzial 2 monety, przy uniwersum gate-tradera = 26.
# Default zachowuje stare zachowanie, szerokosc ustawia unit shadow-eval.service.
# UWAGA: paper_state.json jest lustrem dla real_trader_shadow — poszerzenie tej listy
# poszerza to, co MOZE trafic na real. Bariera: SHADOW_REAL_SYMBOLS w mostku.
# Budzet czasu: ~5,5 s/symbol (I/O), timer 180 s -> sufit ok. 12 symboli.
SYMBOLS = [s.strip().upper() for s in
           os.getenv("SHADOW_EVAL_SYMBOLS", "SOL,AVAX").split(",") if s.strip()]
SHADOW_DIR = Path(os.getenv("SHADOW_STATE_DIR", "/opt/scanner/state/shadow"))
PAPER_STATE_PATH = Path(
    os.getenv("SHADOW_PAPER_STATE_PATH", str(SHADOW_DIR / "paper_state.json"))
)

# ---- stałe MECHANICZNE (§5.3 / §15.7) — zamrożone, nie strojone na <50 sygnałach ----
COST_BUDGET = 0.0018        # 0,10% fees + 0,08% slip (round-trip w cenie)
MAX_COST_R = 0.30           # filtr kosztowy (skip gdy SL ciaśniejszy niż ~0,6%)
MIN_RR_NET = 3.0            # A: target po koszcie
AGG_FLIP = 0.60             # C6 flip agresji (LONG); SHORT: <= 0.40
TAKER_IGNITION = 0.58       # B4 / (C nie używa)
STALE_PX = 0.0015           # C8/D4 staleness (0,15% = 1,5×fee round-trip)
SL_BUF_ATR = 0.25           # bufor SL w ATR
BE_TRAIL_R = 2.0            # późne BE / trailing po +2R
FUNDING_LO = 0.15           # §15.7 seed
FUNDING_HI = 0.85           # §15.7 seed
OI_ELEVATED = 0.0           # §15.7 seed ("powyżej średniej 20d")
BREAKOUT_SL_ATR = 1.5       # C: SL = 1,5×ATR1h
DONCHIAN = (20, 40, 80)     # C: kanały ensemble

# first_fail enum (§9.4 + §16.4)
FF = {
    "DATA_STALE", "SESSION_YOUNG", "NO_SWEEP", "NO_RECLAIM", "TREND_BLOCK",
    "NO_ABSORPTION", "NO_FLIP", "WHALE_VETO", "PX_RAN", "COST_R", "NO_TARGET_RR",
    "RANGE_TOO_TIGHT", "COLLISION", "MAX_OPEN",
    # C:
    "CROWD_STALE", "DATA_INCOMPLETE", "NO_BREAKOUT", "TREND_4H_BLOCK", "CROWD_CHASE",
    # B:
    "NO_REGIME", "NO_ZONE", "NO_IGNITION", "NO_TP",
}


# ============================ MATH HELPERS ============================

def sma(vals, n):
    if len(vals) < n:
        return None
    return sum(vals[-n:]) / n


def ema(vals, n):
    if not vals:
        return []
    k = 2 / (n + 1)
    e = vals[0]
    out = [e]
    for v in vals[1:]:
        e = v * k + e * (1 - k)
        out.append(e)
    return out


def atr14(candles):
    """ATR14 (Wilder-ish, simple mean of TR) na liście świec-dictów."""
    if len(candles) < 15:
        return None
    trs = []
    for i in range(1, len(candles)):
        h, l, pc = candles[i]["high"], candles[i]["low"], candles[i - 1]["close"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs[-14:]) / 14


def pctile(values, cur):
    return sum(1 for x in values if x <= cur) / len(values) if values else None


# ============================ DATA LOADING ============================

def _gate_public():
    import ccxt
    ex = ccxt.gateio({"options": {"defaultType": "swap"}, "enableRateLimit": True})
    return ex


def fetch_candles(ex, symbol, tf, limit):
    """OHLCV z Gate PUBLIC (bez kluczy). Zwraca listę dictów, ostatni bar (forming)
    ODRZUCONY — operujemy tylko na ZAMKNIĘTYCH świecach (jak runner)."""
    pair = f"{symbol}/USDT:USDT"
    bars = ex.fetch_ohlcv(pair, timeframe=tf, limit=limit)
    out = [{"ts": b[0], "open": b[1], "high": b[2], "low": b[3],
            "close": b[4], "volume": b[5]} for b in bars]
    return out[:-1] if len(out) > 1 else out


def load_of(symbol):
    try:
        from v6_zones.orderflow_live import load_of_state
        return load_of_state(symbol)
    except Exception:
        return None


def load_crowding(symbol):
    try:
        from v6_zones.crowding_poller import read_crowding
        return read_crowding(symbol)
    except Exception:
        return None


# ============================ LEVELS / TREND ============================

def htf_levels(c1d):
    """PDL/PDH/PWL/PWH/day_open policzone WPROST z 1d (środek = realny poziom,
    omija band±0,15% z modułu htf_levels — CHECK #1)."""
    if len(c1d) < 8:
        return {}
    prev = c1d[-1]                     # ostatnia ZAMKNIĘTA świeca dzienna = "wczoraj"
    lv = {"PDH": prev["high"], "PDL": prev["low"], "DOpen": c1d[-1]["open"]}
    # tydzień: 7 ostatnich dni jako proxy poprzedniego tygodnia (uproszczenie shadow)
    wk = c1d[-8:-1]
    if wk:
        lv["PWH"] = max(b["high"] for b in wk)
        lv["PWL"] = min(b["low"] for b in wk)
    return lv


def vwap_daily(c1h):
    """Anchored VWAP od początku bieżącego dnia UTC (z 1h)."""
    if not c1h:
        return None
    day0 = (c1h[-1]["ts"] // 86400000) * 86400000
    num = den = 0.0
    for b in c1h:
        if b["ts"] >= day0:
            tp = (b["high"] + b["low"] + b["close"]) / 3
            num += tp * b["volume"]
            den += b["volume"]
    return num / den if den > 0 else None


def trend_1d(c1d):
    closes = [b["close"] for b in c1d]
    s = ema(closes, 50) if len(closes) >= 50 else None  # placeholder guard
    sm = sma(closes, 50)
    if sm is None or len(closes) < 60:
        return "NEUTRAL"
    sm_now = sma(closes[: ], 50)
    sm_prev = sma(closes[:-10], 50)
    if closes[-1] > sm_now and sm_now > sm_prev:
        return "UP"
    if closes[-1] < sm_now and sm_now < sm_prev:
        return "DOWN"
    return "NEUTRAL"


# ============================ SHADOW LOGGER ============================

def append_shadow(rec):
    """Zapisuje rekord shadow i tlumi duplikaty pelnych sygnalow."""
    rec.setdefault("ts_utc", datetime.now(timezone.utc).isoformat())
    if rec.get("type") == "signal":
        try:
            created, _ = register_signal(PAPER_STATE_PATH, rec)
            if not created:
                return False
        except Exception as exc:
            # Nie tracimy surowego sygnalu, nawet gdy warstwa paper ma problem.
            rec = dict(rec)
            rec["paper_tracker_warning"] = str(exc)
    SHADOW_DIR.mkdir(parents=True, exist_ok=True)
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    with (SHADOW_DIR / f"shadow_{day}.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, default=str) + "\n")
    return True


def _first_fail(conds, order):
    """Zwraca kod pierwszego niespełnionego warunku (BEZ short-circuit — conds już
    ma policzone WSZYSTKIE). None gdy wszystko True."""
    for code, ok in order:
        if not ok:
            return code
    return None


# ============================ SILNIK A: SWEEP & RECLAIM ============================

def engine_a(symbol, c5m, c1d, c1h, of, cr, trend):
    if len(c5m) < 3 or not of:
        return
    px = of.get("last_price")
    lv = htf_levels(c1d)
    atr = atr14(c1h)
    vwd = vwap_daily(c1h)
    if px is None or atr is None or not lv:
        return

    last3 = c5m[-3:]
    of5 = of.get("of_5m", {}) or {}
    of15 = of.get("of_15m", {}) or {}
    fp = of.get("fp_last_bar", {}) or {}

    # LONG na PDL/PWL, SHORT na PDH/PWH
    for side, levels in (("long", ["PDL", "PWL"]), ("short", ["PDH", "PWH"])):
        for lname in levels:
            if lname not in lv:
                continue
            L = lv[lname]
            lo3 = min(b["low"] for b in last3)
            hi3 = max(b["high"] for b in last3)
            if side == "long":
                swept = lo3 < L
                reclaimed = last3[-1]["close"] > L
                trend_ok = trend != "DOWN"
                absorbed = of5.get("cvd", 0) < 0
                flipped = of.get("aggressive_flow_ratio_60s", 0) >= AGG_FLIP and fp.get("delta", 0) > 0
                whale_ok = of15.get("whale_net", 0) >= 0
                fresh_px = px <= last3[-1]["close"] * (1 + STALE_PX)
                sl = lo3 - SL_BUF_ATR * atr
                cands = [lv.get(k) for k in ("DOpen", "PDH", "PWH")] + [vwd]
                cands = [t for t in cands if t is not None and t > px]
                tp = min(cands) if cands else None
            else:
                swept = hi3 > L
                reclaimed = last3[-1]["close"] < L
                trend_ok = trend != "UP"
                absorbed = of5.get("cvd", 0) > 0
                flipped = of.get("aggressive_flow_ratio_60s", 1) <= (1 - AGG_FLIP) and fp.get("delta", 0) < 0
                whale_ok = of15.get("whale_net", 0) <= 0
                fresh_px = px >= last3[-1]["close"] * (1 - STALE_PX)
                sl = hi3 + SL_BUF_ATR * atr
                cands = [lv.get(k) for k in ("DOpen", "PDL", "PWL")] + [vwd]
                cands = [t for t in cands if t is not None and t < px]
                tp = max(cands) if cands else None

            risk = abs(px - sl)
            cost_r = COST_BUDGET / risk * px if risk > 0 else 9.99
            cost_ok = cost_r <= MAX_COST_R
            if tp is not None and risk > 0:
                rr_net = (abs(tp - px) / risk) - cost_r
            else:
                rr_net = None
            target_ok = rr_net is not None and rr_net >= MIN_RR_NET

            conds = {
                "C0a": bool(of.get("connection_ok") and of.get("freshness_sec", 1e9) <= 90),
                "C0b": of.get("session_age_h", 0) >= 1.0,
                "C1": True,
                "C2": bool(swept), "C3": bool(reclaimed), "C4": bool(trend_ok),
                "C5": bool(absorbed), "C6": bool(flipped), "C7": bool(whale_ok),
                "C8": bool(fresh_px), "C10": bool(cost_ok), "C11": bool(target_ok),
                "C12": True,  # shadow: brak pozycji
            }
            order = [
                ("DATA_STALE", conds["C0a"]), ("SESSION_YOUNG", conds["C0b"]),
                ("NO_SWEEP", conds["C2"]), ("NO_RECLAIM", conds["C3"]),
                ("TREND_BLOCK", conds["C4"]), ("NO_ABSORPTION", conds["C5"]),
                ("NO_FLIP", conds["C6"]), ("WHALE_VETO", conds["C7"]),
                ("PX_RAN", conds["C8"]), ("COST_R", conds["C10"]),
                ("NO_TARGET_RR", conds["C11"]), ("COLLISION", conds["C12"]),
            ]
            ff = _first_fail(conds, order)
            # tylko sweep+reclaim warte zapisu (inaczej spam co cykl na każdym poziomie)
            if not (swept and reclaimed):
                continue
            cr_fade = _cr_fade_ok(cr, side)
            rec = {
                "type": "signal" if ff is None else "skip",
                "symbol": symbol, "strategy": "SWEEP_RECLAIM", "side": side,
                "signal_key": f"{symbol}|SWEEP_RECLAIM|{lname}|{last3[-1]['ts']}",
                "conditions": conds, "first_fail": ff,
                "raw": {
                    "px": px, "lvl": L, "lvl_type": lname, "sweep_extreme": lo3 if side == "long" else hi3,
                    "sl": sl, "tp": tp, "cost_r": round(cost_r, 4),
                    "rr_net": round(rr_net, 3) if rr_net is not None else None,
                    "aggressive_flow_ratio_60s": of.get("aggressive_flow_ratio_60s"),
                    "of_5m": {"cvd": of5.get("cvd"), "vol": of5.get("vol"),
                              "trades": of5.get("trades"), "taker_buy_ratio": of5.get("taker_buy_ratio")},
                    "of_15m": {"whale_net": of15.get("whale_net"), "whale_count": of15.get("whale_count")},
                    "of_60m": {"cvd": (of.get("of_60m", {}) or {}).get("cvd"),
                               "vol": (of.get("of_60m", {}) or {}).get("vol")},
                    "fp_delta": fp.get("delta"), "absorption_score_5m": of.get("absorption_score_5m"),
                    "freshness_sec": of.get("freshness_sec"), "session_age_h": of.get("session_age_h"),
                    "atr_1h": atr, "trend": trend, "crowding": _cr_raw(cr, cr_fade),
                },
            }
            append_shadow(rec)


# ============================ SILNIK C: ENSEMBLE BREAKOUT ============================

def engine_c(symbol, c1h, c4h, of, cr, trend):
    if cr is None:
        append_shadow({"type": "skip", "symbol": symbol, "strategy": "ENSEMBLE_BREAKOUT",
                       "first_fail": "CROWD_STALE", "raw": {}})
        return
    if len(c1h) < 120 or len(c4h) < 21:
        append_shadow({"type": "skip", "symbol": symbol, "strategy": "ENSEMBLE_BREAKOUT",
                       "first_fail": "DATA_INCOMPLETE", "raw": {"n1h": len(c1h), "n4h": len(c4h)}})
        return
    atr = atr14(c1h)
    px = of.get("last_price") if (of and of.get("connection_ok") and of.get("freshness_sec", 1e9) <= 90) else c1h[-1]["close"]
    close_brk = c1h[-1]["close"]
    ema4 = ema([b["close"] for b in c4h], 20)[-1]
    fp = cr.get("funding_pctile_30d")

    def dc_hi(n):
        return max(b["high"] for b in c1h[-(n + 1):-1])

    def dc_lo(n):
        return min(b["low"] for b in c1h[-(n + 1):-1])

    for side in ("long", "short"):
        if side == "long":
            score = sum(close_brk > dc_hi(n) for n in DONCHIAN)
            filt = c4h[-1]["close"] > ema4
            anti = (fp is None) or (fp < FUNDING_HI)
            sl = px - BREAKOUT_SL_ATR * atr
            px_ran = px <= close_brk + SL_BUF_ATR * atr
            ff_break = "NO_BREAKOUT"
        else:
            score = sum(close_brk < dc_lo(n) for n in DONCHIAN)
            filt = c4h[-1]["close"] < ema4
            anti = (fp is None) or (fp > FUNDING_LO)
            sl = px + BREAKOUT_SL_ATR * atr
            px_ran = px >= close_brk - SL_BUF_ATR * atr
            ff_break = "NO_BREAKOUT"
        risk = abs(px - sl)
        cost_r = COST_BUDGET / risk * px if risk > 0 else 9.99
        conds = {
            "D0a": True, "D0b": True,
            "D1": score >= 2, "D2": bool(filt), "D3": bool(anti),
            "D4": bool(px_ran), "D6": cost_r <= MAX_COST_R, "D7": True,
        }
        order = [
            ("NO_BREAKOUT", conds["D1"]), ("TREND_4H_BLOCK", conds["D2"]),
            ("CROWD_CHASE", conds["D3"]), ("PX_RAN", conds["D4"]),
            ("COST_R", conds["D6"]), ("COLLISION", conds["D7"]),
        ]
        ff = _first_fail(conds, order)
        if score < 1:
            continue  # nic się nie wybiło tą stroną — nie spamuj
        append_shadow({
            "type": "signal" if ff is None else "skip",
            "symbol": symbol, "strategy": "ENSEMBLE_BREAKOUT", "side": side,
            "signal_key": f"{symbol}|BREAKOUT|{side}|{c1h[-1]['ts']}",
            "conditions": conds, "first_fail": ff,
            "raw": {
                "px": px, "close_brk": close_brk, "sl": sl, "cost_r": round(cost_r, 4),
                "trend_score": score, "ema20_4h": ema4,
                "dc_hi_20": dc_hi(20), "dc_hi_40": dc_hi(40), "dc_hi_80": dc_hi(80),
                "atr_1h": atr, "trend_1d": trend, "crowding": _cr_raw(cr, None),
            },
        })


# ============================ SILNIK B: TREND IGNITION RUNNER ============================

def engine_b(symbol, c1h, c1d, of, cr, trend):
    """§9.3 — wariant. Uproszczony do shadow: reżim trend + korekta do AVWAP−band + ignition OF.
    OB-detekcja przez find_order_blocks zostaje jako TODO (dopiszemy po pierwszych danych A/C)."""
    if not of:
        return
    px = of.get("last_price")
    atr = atr14(c1h)
    vwd = vwap_daily(c1h)
    if px is None or atr is None or vwd is None or len(c1h) < 60:
        return
    of5 = of.get("of_5m", {}) or {}
    of15 = of.get("of_15m", {}) or {}
    fp = of.get("fp_last_bar", {}) or {}
    # zone proxy: pasmo VWAP daily −1σ..0 (LONG) — sigma z odchyleń typical-price w dniu
    for side in ("long", "short"):
        if side == "long" and trend != "UP":
            continue
        if side == "short" and trend != "DOWN":
            continue
        in_zone = abs(px - vwd) / px <= 0.003  # proxy: blisko VWAP daily
        if side == "long":
            ign = of15.get("whale_net", 0) > 0 and of5.get("taker_buy_ratio", 0) >= TAKER_IGNITION and fp.get("delta", 0) > 0
            sl = px - (atr * 1.0)
        else:
            ign = of15.get("whale_net", 0) < 0 and of5.get("taker_buy_ratio", 1) <= (1 - TAKER_IGNITION) and fp.get("delta", 0) < 0
            sl = px + (atr * 1.0)
        risk = abs(px - sl)
        cost_r = COST_BUDGET / risk * px if risk > 0 else 9.99
        conds = {
            "B0": bool(of.get("connection_ok") and of.get("freshness_sec", 1e9) <= 90),
            "B1": True, "B3": bool(in_zone), "B4": bool(ign), "B6": cost_r <= MAX_COST_R,
        }
        order = [
            ("DATA_STALE", conds["B0"]), ("NO_REGIME", conds["B1"]),
            ("NO_ZONE", conds["B3"]), ("NO_IGNITION", conds["B4"]), ("COST_R", conds["B6"]),
        ]
        ff = _first_fail(conds, order)
        if not in_zone:
            continue
        append_shadow({
            "type": "signal" if ff is None else "skip",
            "symbol": symbol, "strategy": "TREND_RUNNER", "side": side,
            "signal_key": f"{symbol}|TREND_RUNNER|{side}|{c1h[-1]['ts']}",
            "conditions": conds, "first_fail": ff,
            "raw": {"px": px, "vwap_daily": vwd, "sl": sl, "cost_r": round(cost_r, 4),
                    "atr_1h": atr, "trend": trend, "crowding": _cr_raw(cr, None),
                    "note": "OB-zone detekcja TODO — na razie proxy VWAP-band"},
        })


# ============================ CROWDING HELPERS ============================

def _cr_fade_ok(cr, side):
    if not cr or cr.get("funding_pctile_30d") is None or cr.get("oi_vs_mean_20d") is None:
        return None
    f, oi = cr["funding_pctile_30d"], cr["oi_vs_mean_20d"]
    if side == "long":
        return f <= FUNDING_LO and oi >= OI_ELEVATED     # shorty zatłoczone = paliwo squeeze w górę
    return f >= FUNDING_HI and oi >= OI_ELEVATED


def _cr_raw(cr, cr_fade):
    if not cr:
        return {"available": False}
    return {
        "available": True,
        "funding_pctile_30d": cr.get("funding_pctile_30d"), "funding_now": cr.get("funding_now"),
        "oi_vs_mean_20d": cr.get("oi_vs_mean_20d"), "oi_sufficient": cr.get("oi_sufficient"),
        "lsr_taker": cr.get("lsr_taker"), "long_liq_usd": cr.get("long_liq_usd"),
        "short_liq_usd": cr.get("short_liq_usd"), "cr_fade_ok": cr_fade,
    }


# ============================ MAIN ============================

def evaluate_symbol(ex, symbol):
    c1d = fetch_candles(ex, symbol, "1d", 200)
    c1h = fetch_candles(ex, symbol, "1h", 400)
    # 1000 barow = ok. 83 h. Resolver odtwarza przebieg po przerwie i pokrywa
    # pelny TIMEOUT_72H bez dodatkowego requestu.
    c5m = fetch_candles(ex, symbol, "5m", 1000)
    c4h = fetch_candles(ex, symbol, "4h", 200)
    of = load_of(symbol)
    cr = load_crowding(symbol)
    trend = trend_1d(c1d)
    append_shadow({"type": "heartbeat", "symbol": symbol, "trend_1d": trend,
                   "of_fresh": (of or {}).get("freshness_sec"), "of_ok": bool(of and of.get("connection_ok")),
                   "cr_ok": bool(cr), "n5m": len(c5m), "n1h": len(c1h), "n4h": len(c4h)})
    try:
        engine_a(symbol, c5m, c1d, c1h, of, cr, trend)
    except Exception as e:
        append_shadow({"type": "error", "symbol": symbol, "engine": "A", "error": str(e)})
    try:
        engine_c(symbol, c1h, c4h, of, cr, trend)
    except Exception as e:
        append_shadow({"type": "error", "symbol": symbol, "engine": "C", "error": str(e)})
    try:
        engine_b(symbol, c1h, c1d, of, cr, trend)
    except Exception as e:
        append_shadow({"type": "error", "symbol": symbol, "engine": "B", "error": str(e)})
    try:
        resolutions = resolve_symbol(PAPER_STATE_PATH, symbol, c5m, c1h)
        logged = []
        for record in resolutions:
            if append_shadow(record):
                logged.append(record["signal_key"])
        mark_resolutions_logged(PAPER_STATE_PATH, logged)
    except Exception as e:
        append_shadow({"type": "error", "symbol": symbol, "engine": "PAPER_RESOLVER", "error": str(e)})


def main():
    try:
        bootstrap_from_logs(SHADOW_DIR, PAPER_STATE_PATH)
    except Exception as e:
        append_shadow({"type": "error", "engine": "PAPER_BOOTSTRAP", "error": str(e)})
    ex = _gate_public()
    for sym in SYMBOLS:
        try:
            evaluate_symbol(ex, sym)
        except Exception as e:
            append_shadow({"type": "error", "symbol": sym, "error": str(e)})
    try:
        write_report(
            PAPER_STATE_PATH,
            SHADOW_DIR / "paper_report.json",
            SHADOW_DIR / "paper_report.md",
        )
    except Exception as e:
        append_shadow({"type": "error", "engine": "PAPER_REPORT", "error": str(e)})
    print(f"shadow eval done {datetime.now(timezone.utc).isoformat()} -> {SHADOW_DIR}")


if __name__ == "__main__":
    main()
