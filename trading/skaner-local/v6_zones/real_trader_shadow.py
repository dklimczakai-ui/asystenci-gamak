"""real_trader_shadow.py — mostek REAL dla systemu Shadow Fable 5 (Gate.io).

Decyzja Daniela 2026-07-12: strategia shadow (Sweep&Reclaim / Ensemble Breakout /
Trend Runner) wchodzi na real z ryzykiem $3/pozycję, RÓWNOLEGLE do gate-tradera.

Zasada działania: LUSTRO paper trackera.
  - Wejście: nowy OTWARTY paper trade (paper_state.json) z ŚWIEŻYM sygnałem
    (max SHADOW_REAL_MAX_SIGNAL_AGE_MIN) -> market entry + SL na giełdzie.
    TP na giełdzie tylko gdy sygnał ma stały TP (silnik A); runnery (B/C) bez TP.
  - Zarządzanie: co cykl synchronizujemy SL na giełdzie z `sl_current` paper
    trackera (BE po +2R, trailing 3x1h low/high +/- 0.25xATR — liczy tracker,
    my tylko ratchetujemy stopa na giełdzie w tę samą stronę).
  - Wyjście: SL/TP wypełnia się na giełdzie; gdy paper trade zamknie się
    (SL/BE/TP/TIMEOUT_72H), a real noga wciąż żyje -> zamykamy market + sprzątamy.
  - Guardy: wspólne z gate-traderem (GateV61Executor.guards_ok): max otwartych
    na koncie, kolizja per symbol, cooldown 24h po realnej stracie, daily DD.

Audit: S3 trading-scanner-state/shadow_fable5_real/audit/YYYY-MM-DD/trades.jsonl
Stan mostka: /opt/scanner/state/shadow_real_state.json (nogi + decyzje per signal_key).
Env:
  SHADOW_REAL_ENABLE (default 1), SHADOW_REAL_RISK_USD (default 3),
  SHADOW_REAL_MAX_OPEN (default 3), SHADOW_REAL_MAX_DD_USD (default 15),
  SHADOW_REAL_MAX_SIGNAL_AGE_MIN (default 9), SHADOW_REAL_MAX_PX_DRIFT_PCT (default 0.3),
  SHADOW_PAPER_STATE_PATH (jak w shadow_evaluator),
  SHADOW_REAL_SYMBOLS (default pusty = bez ograniczenia) — biala lista symboli, ktorych
    mostek moze dotknac na realu. BARIERA EKSPOZYCJI: paper moze mierzyc szersze
    uniwersum, real zostaje waski dopoki dane nie uzasadnia poszerzenia.
  SHADOW_REAL_BLOCK_ENGINES (default pusty) — czarna lista silnikow po polu `strategy`
    paper trackera, rozdzielona przecinkami, case-insensitive. Sygnaly zablokowanego
    silnika nie trafiaja na real (paper mierzy je dalej).
    UWAGA: filtrujemy po `pt["strategy"]` (np. `ENSEMBLE_BREAKOUT`), NIE po drugim polu
    `signal_key` — tam ten sam silnik nazywa sie `BREAKOUT`.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from v6_zones.gate_executor import GateV61Executor
from v6_zones.real_trader_weex import telegram_send

SHADOW_DIR = Path(os.getenv("SHADOW_STATE_DIR", "/opt/scanner/state/shadow"))
PAPER_STATE_PATH = Path(os.getenv("SHADOW_PAPER_STATE_PATH", str(SHADOW_DIR / "paper_state.json")))
BRIDGE_STATE_PATH = Path(os.getenv("SHADOW_REAL_STATE_PATH", "/opt/scanner/state/shadow_real_state.json"))

ENABLE = os.getenv("SHADOW_REAL_ENABLE", "1").lower() not in ("0", "false", "off")
RISK_USD = float(os.getenv("SHADOW_REAL_RISK_USD", "3"))
MAX_OPEN = int(os.getenv("SHADOW_REAL_MAX_OPEN", "3"))
MAX_DD_USD = float(os.getenv("SHADOW_REAL_MAX_DD_USD", "15"))
MAX_SIGNAL_AGE_MIN = float(os.getenv("SHADOW_REAL_MAX_SIGNAL_AGE_MIN", "9"))
MAX_PX_DRIFT_PCT = float(os.getenv("SHADOW_REAL_MAX_PX_DRIFT_PCT", "0.3"))
SL_SYNC_MIN_DELTA_PCT = float(os.getenv("SHADOW_REAL_SL_SYNC_MIN_DELTA_PCT", "0.05"))
# 2026-08-03 (Daniel): TREND_RUNNER odciety od realu — paper -21.8R/39 tradow,
# real -$10.28/10 tradow (2 wygrane). Paper mierzy go dalej.
BLOCK_ENGINES = {s.strip().upper() for s in
                 os.getenv("SHADOW_REAL_BLOCK_ENGINES", "").split(",") if s.strip()}
# 2026-08-03: BARIERA EKSPOZYCJI. Mostek jest lustrem paper trackera, wiec poszerzenie
# uniwersum w shadow_evaluator automatycznie poszerzyloby REAL. Ta lista odcina to
# sprzezenie: paper moze mierzyc 12 monet, real dotyka tylko tych z allowlisty.
# Pusta lista = brak ograniczenia (zachowanie sprzed zmiany).
ALLOW_SYMBOLS = {s.strip().upper() for s in
                 os.getenv("SHADOW_REAL_SYMBOLS", "").split(",") if s.strip()}

CLIENT_PREFIX = "t-shdw-"
S3_BUCKET = "trading-scanner-state-098456445101"
S3_PREFIX = "shadow_fable5_real"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_audit(record: dict) -> None:
    record.setdefault("ts", _now_iso())
    line = json.dumps(record, default=str) + "\n"
    try:
        import boto3
        s3 = boto3.client("s3", region_name="eu-central-1")
        key = f"{S3_PREFIX}/audit/{datetime.now(timezone.utc).strftime('%Y-%m-%d')}/trades.jsonl"
        try:
            existing = s3.get_object(Bucket=S3_BUCKET, Key=key)["Body"].read().decode("utf-8")
        except Exception:
            existing = ""
        s3.put_object(Bucket=S3_BUCKET, Key=key, Body=(existing + line).encode("utf-8"),
                      ContentType="application/x-ndjson")
        return
    except Exception as e:
        print(f"[shadow-real] s3 audit fail: {e}")
    fallback = Path(__file__).parent / "reports" / "shadow_real_audit"
    fallback.mkdir(parents=True, exist_ok=True)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with (fallback / f"{day}.jsonl").open("a", encoding="utf-8") as f:
        f.write(line)


def load_bridge_state() -> dict:
    try:
        if BRIDGE_STATE_PATH.exists():
            return json.loads(BRIDGE_STATE_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[shadow-real] state load fail: {e}")
    return {"legs": {}, "decisions": {}}


def save_bridge_state(state: dict) -> None:
    BRIDGE_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BRIDGE_STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def load_paper_trades() -> dict:
    try:
        return json.loads(PAPER_STATE_PATH.read_text(encoding="utf-8")).get("trades", {})
    except Exception as e:
        print(f"[shadow-real] paper state unreadable: {e}")
        return {}


def _pair(symbol: str) -> str:
    return f"{symbol}/USDT:USDT"


def _signal_age_min(pt: dict) -> float:
    try:
        ts = datetime.fromisoformat(str(pt["signal_ts"]).replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - ts).total_seconds() / 60
    except Exception:
        return 1e9


def _close_leg_market(executor: GateV61Executor, leg: dict, reason: str) -> dict:
    """Zachowaj zabezpieczenia do potwierdzenia zamkniecia reduce-only."""
    symbol = leg["pair"]
    close_side = "sell" if leg["side"] == "long" else "buy"
    try:
        close_id = leg.get("close_order_id")
        if not close_id:
            order = executor.ex.create_order(
                symbol=symbol, type="market", side=close_side, amount=float(leg["contracts"]),
                params={"reduceOnly": True, "text": (CLIENT_PREFIX + "close")[:30]},
            )
            close_id = str(order.get("id") or "")
            if not close_id:
                return {"ok": False, "reason": f"{reason} | close_id_missing"}
            leg["close_order_id"] = close_id
        status = executor._fetch_order_status(close_id, symbol, trigger=False)
        if status != "closed":
            if status == "canceled":
                leg.pop("close_order_id", None)
            return {"ok": False, "reason": f"{reason} | close_unconfirmed:{status}"}
        cleanup = []
        for oid, trig in ((leg.get("sl_order_id"), True), (leg.get("tp_order_id"), False)):
            if oid:
                ok, detail = executor._cancel_order_safe(str(oid), symbol, trigger=trig)
                if not ok:
                    cleanup.append({"id": str(oid), "trigger": trig, "reason": detail})
        leg["cleanup_pending"] = cleanup
        return {"ok": True, "reason": reason}
    except Exception as e:
        return {"ok": False, "reason": f"{reason} | close_fail: {e}"}


def manage_legs(executor: GateV61Executor, state: dict, paper: dict) -> None:
    for key, leg in state.get("legs", {}).items():
        if leg.get("cleanup_pending"):
            pending = []
            for order in leg["cleanup_pending"]:
                ok, _ = executor._cancel_order_safe(order["id"], leg["pair"], trigger=order["trigger"])
                if not ok:
                    pending.append(order)
            leg["cleanup_pending"] = pending
        if leg.get("status") != "open":
            continue
        symbol = leg["pair"]
        pt = paper.get(key)

        sl_status = executor._fetch_order_status(str(leg.get("sl_order_id") or ""), symbol, trigger=True)
        tp_status = executor._fetch_order_status(str(leg.get("tp_order_id") or ""), symbol, trigger=False) if leg.get("tp_order_id") else "missing"

        # 1. Wypelnienie na gieldzie
        if sl_status == "closed" or tp_status == "closed":
            exit_kind = "sl" if sl_status == "closed" else "tp"
            sibling = leg.get("tp_order_id") if exit_kind == "sl" else leg.get("sl_order_id")
            if sibling:
                ok, detail = executor._cancel_order_safe(str(sibling), symbol, trigger=(exit_kind == "tp"))
                if not ok:
                    leg.setdefault("cleanup_pending", []).append(
                        {"id": str(sibling), "trigger": exit_kind == "tp", "reason": detail})
            if leg.get("close_order_id"):
                ok, detail = executor._cancel_order_safe(str(leg["close_order_id"]), symbol, trigger=False)
                if not ok and executor._fetch_order_status(str(leg["close_order_id"]), symbol) not in ("closed", "canceled"):
                    leg.setdefault("cleanup_pending", []).append(
                        {"id": str(leg["close_order_id"]), "trigger": False, "reason": detail})
            leg["close_pending"] = False
            initial_stop = abs(float(leg.get("sl_price", 0)) - float(leg.get("sl_init", 0))) < 1e-12
            if exit_kind == "sl" and initial_stop:
                ex_state = executor._load_state()
                executor._mark_sl_cooldown(ex_state, symbol, leg["side"])
                executor._save_state(ex_state)
            exit_price = leg.get("sl_price") if exit_kind == "sl" else leg.get("tp")
            realized = _estimate_leg_pnl(leg, float(exit_price or 0))
            if realized is not None:
                _add_realized(state, realized)
            leg["status"] = f"closed_{exit_kind}"
            leg["closed_at"] = _now_iso()
            append_audit({"system": "shadow_real", "action": "leg_closed", "signal_key": key,
                          "symbol": symbol, "reason": f"{exit_kind}_filled",
                          "stop_was_initial": initial_stop,
                          "realized_est_usd": round(realized, 4) if realized is not None else None})
            telegram_send(f"*SHADOW-REAL | EXIT*\n`{key}`\nreason: `{exit_kind}_filled`")
            continue

        # 2. Paper zamkniety, real wciaz otwarty -> lustro: zamykamy
        if pt is None:
            append_audit({"system": "shadow_real", "action": "paper_state_unavailable",
                          "signal_key": key, "symbol": symbol})
            continue
        if pt.get("status") == "closed":
            outcome = (pt or {}).get("outcome", "paper_trade_missing")
            res = _close_leg_market(executor, leg, f"paper_closed_{outcome}")
            mirror_exit = (pt or {}).get("exit_price")
            realized = _estimate_leg_pnl(leg, float(mirror_exit)) if (res["ok"] and mirror_exit) else None
            if realized is not None:
                _add_realized(state, realized)
            leg["status"] = "closed_mirror" if res["ok"] else "open"
            leg["close_pending"] = not res["ok"]
            if res["ok"]:
                leg["closed_at"] = _now_iso()
            append_audit({"system": "shadow_real", "action": "leg_closed_mirror" if res["ok"] else "leg_close_retry", "signal_key": key,
                          "symbol": symbol, "paper_outcome": outcome, "close_ok": res["ok"],
                          "reason": res["reason"],
                          "realized_est_usd": round(realized, 4) if realized is not None else None})
            telegram_send(f"*SHADOW-REAL | MIRROR EXIT*\n`{key}`\npaper outcome: `{outcome}` close_ok: `{res['ok']}`")
            continue

        # 3. Sync trailing: sl_current z paper trackera -> stop na gieldzie (tylko ratchet)
        paper_sl = float(pt.get("sl_current") or 0)
        real_sl = float(leg.get("sl_price") or 0)
        if paper_sl <= 0 or real_sl <= 0:
            continue
        improved = paper_sl > real_sl if leg["side"] == "long" else paper_sl < real_sl
        if not improved or abs(paper_sl - real_sl) / real_sl * 100 < SL_SYNC_MIN_DELTA_PCT:
            continue
        close_side = "sell" if leg["side"] == "long" else "buy"
        try:
            new_sl = executor.ex.create_order(
                symbol=symbol, type="market", side=close_side, amount=float(leg["contracts"]),
                params={"stopLossPrice": paper_sl, "reduceOnly": True,
                        "text": (CLIENT_PREFIX + "trail")[:30]},
            )
            new_id = str(new_sl.get("id", "") or "")
            if not new_id:
                raise RuntimeError("trail stop returned no id")
        except Exception as e:
            append_audit({"system": "shadow_real", "action": "trail_error", "signal_key": key,
                          "symbol": symbol, "reason": str(e)})
            continue
        cancel_ok, cancel_reason = executor._cancel_order_safe(str(leg.get("sl_order_id") or ""), symbol, trigger=True)
        if not cancel_ok:
            executor._cancel_order_safe(new_id, symbol, trigger=True)
            append_audit({"system": "shadow_real", "action": "trail_error", "signal_key": key,
                          "symbol": symbol, "reason": f"old_sl_cancel_fail: {cancel_reason}"})
            continue
        leg["sl_order_id"] = new_id
        leg["sl_price"] = paper_sl
        append_audit({"system": "shadow_real", "action": "trail_synced", "signal_key": key,
                      "symbol": symbol, "new_sl": paper_sl, "stop_kind": pt.get("stop_kind")})


def open_new_legs(executor: GateV61Executor, state: dict, paper: dict) -> None:
    legs = state.setdefault("legs", {})
    decisions = state.setdefault("decisions", {})
    if any(leg.get("close_pending") or leg.get("cleanup_pending") for leg in legs.values()):
        return
    for key, pt in paper.items():
        if pt.get("status") != "open" or key in legs or key in decisions:
            continue
        sym_up = str(pt.get("symbol") or "").upper()
        if ALLOW_SYMBOLS and sym_up not in ALLOW_SYMBOLS:
            decisions[key] = {"decision": "skipped_symbol_not_allowed",
                              "symbol": sym_up, "ts": _now_iso()}
            append_audit({"system": "shadow_real", "action": "entry_skip", "signal_key": key,
                          "symbol": sym_up,
                          "reason": f"symbol_not_allowed:{sym_up}"})
            continue
        strategy = str(pt.get("strategy") or "").upper()
        if strategy in BLOCK_ENGINES:
            decisions[key] = {"decision": "skipped_engine_blocked",
                              "strategy": strategy, "ts": _now_iso()}
            append_audit({"system": "shadow_real", "action": "entry_skip", "signal_key": key,
                          "symbol": pt.get("symbol"),
                          "reason": f"engine_blocked:{strategy}"})
            continue
        age = _signal_age_min(pt)
        if age > MAX_SIGNAL_AGE_MIN:
            decisions[key] = {"decision": "skipped_stale", "age_min": round(age, 1), "ts": _now_iso()}
            continue

        symbol = str(pt.get("symbol") or "")
        side = str(pt.get("side") or "")
        entry_paper = float(pt.get("entry") or 0)
        sl = float(pt.get("sl_init") or 0)
        tp = pt.get("tp")
        tp = float(tp) if tp is not None else None
        if not symbol or side not in ("long", "short") or entry_paper <= 0 or sl <= 0:
            decisions[key] = {"decision": "skipped_bad_signal", "ts": _now_iso()}
            continue
        pair = _pair(symbol)

        try:
            ticker = executor.ex.fetch_ticker(pair)
            px = float(ticker.get("last") or ticker.get("close") or 0)
        except Exception as e:
            append_audit({"system": "shadow_real", "action": "entry_skip", "signal_key": key,
                          "reason": f"ticker_fail: {e}"})
            continue
        drift = abs(px - entry_paper) / entry_paper * 100 if entry_paper else 1e9
        if drift > MAX_PX_DRIFT_PCT:
            decisions[key] = {"decision": "skipped_px_drift", "drift_pct": round(drift, 3), "ts": _now_iso()}
            append_audit({"system": "shadow_real", "action": "entry_skip", "signal_key": key,
                          "symbol": pair, "reason": f"px_drift {drift:.2f}% > {MAX_PX_DRIFT_PCT}%"})
            continue

        allowed, reason = executor.guards_ok(pair, side)
        if not allowed:
            # guard chwilowy (np. max_open) -> nie zapisujemy decyzji, sygnal moze wejsc
            # w kolejnym cyklu dopoki jest swiezy
            append_audit({"system": "shadow_real", "action": "entry_deferred_guard", "signal_key": key,
                          "symbol": pair, "reason": reason})
            continue

        place = executor.place_long if side == "long" else executor.place_short
        result = place(pair, sl, tp, planned_entry=entry_paper, min_rr=0.0,
                       attach_tp1=False, record_leg=False, client_prefix=CLIENT_PREFIX)
        record = {
            "system": "shadow_real", "action": "executed" if result.success else "rejected",
            "signal_key": key, "symbol": pair, "side": side,
            "strategy": pt.get("strategy"), "entry_paper": entry_paper,
            "sl": sl, "tp": tp, "risk_usd": RISK_USD,
            "result": {
                "success": result.success, "entry_price": result.entry_price,
                "contracts": result.contracts, "notional": result.notional,
                "entry_order_id": result.entry_order_id, "sl_order_id": result.sl_order_id,
                "tp_order_id": result.tp_order_id, "error": result.error,
            },
        }
        append_audit(record)
        if result.success:
            legs[key] = {
                "status": "open", "pair": pair, "symbol": symbol, "side": side,
                "strategy": pt.get("strategy"), "entry_price": result.entry_price,
                "sl_init": sl, "sl_price": sl, "tp": tp,
                "contracts": result.contracts,
                "risk_usd": float(getattr(result, "actual_risk_usd", 0.0) or 0.0),
                "entry_order_id": result.entry_order_id,
                "sl_order_id": result.sl_order_id, "tp_order_id": result.tp_order_id,
                "created_at": _now_iso(),
            }
            decisions[key] = {"decision": "executed", "ts": _now_iso()}
            telegram_send(
                f"*SHADOW-REAL | EXEC*\n*{symbol}* {side.upper()} `{pt.get('strategy')}`\n"
                f"entry: `{result.entry_price:.6f}` SL: `{sl:.6f}`"
                + (f" TP: `{tp:.6f}`" if tp else " TP: `runner (trailing)`")
                + f"\nrisk: `${RISK_USD:.2f}` contracts: `{result.contracts}`"
            )
        else:
            decisions[key] = {"decision": "rejected", "error": result.error, "ts": _now_iso()}
            telegram_send(f"*SHADOW-REAL | REJECTED*\n*{symbol}* {side.upper()}\nreason: `{result.error}`")


def _daily_realized(state: dict) -> float:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return float(state.get("realized", {}).get(day, 0.0) or 0.0)


def _add_realized(state: dict, pnl: float) -> None:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    realized = state.setdefault("realized", {})
    realized[day] = float(realized.get(day, 0.0) or 0.0) + float(pnl)


def _estimate_leg_pnl(leg: dict, exit_price: float) -> float | None:
    try:
        entry = float(leg["entry_price"])
        sl_init = float(leg["sl_init"])
        risk_usd = float(leg.get("risk_usd") or 0)
        if risk_usd <= 0 or abs(entry - sl_init) <= 0:
            return None
        unit = risk_usd / abs(entry - sl_init)
        sign = 1.0 if leg.get("side") == "long" else -1.0
        return sign * (float(exit_price) - entry) * unit
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def run_once() -> dict:
    if not ENABLE:
        return {"status": "disabled"}
    state = load_bridge_state()
    executor = GateV61Executor(
        risk_per_trade=RISK_USD, leverage=10,
        max_open=MAX_OPEN, max_daily_dd=MAX_DD_USD,
        # 2026-07-12 (Daniel): limity OSOBNE per system — mostek liczy tylko
        # wlasne nogi i wlasny dzienny PnL (closure na stanie tego cyklu)
        open_count_provider=lambda: sum(
            1 for l in state.get("legs", {}).values() if l.get("status") == "open"
        ),
        daily_pnl_provider=lambda: _daily_realized(state),
    )
    if not executor.api_key:
        print("[shadow-real] no gate keys - skip")
        return {"status": "no_api_key"}
    paper = load_paper_trades()
    manage_legs(executor, state, paper)
    open_new_legs(executor, state, paper)
    save_bridge_state(state)
    open_legs = [k for k, l in state.get("legs", {}).items() if l.get("status") == "open"]
    print(f"[shadow-real] done {_now_iso()} open_legs={len(open_legs)} {open_legs}")
    return {"status": "ok", "open_legs": open_legs}


if __name__ == "__main__":
    run_once()
