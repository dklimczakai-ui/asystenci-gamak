"""Gate.io executor for v6.1 (analog WeexExecutor).

CCXT-based wrapper for opening/closing futures positions on Gate.io with:
  - Dynamic sizing ($1 risk per trade — TEST PHASE)
  - Leverage 10×
  - Auto SL + TP attached on exchange
  - Collision detection vs v5 (skip if v5 already has open position on same symbol)
  - Custom client_oid prefix "t-v61-" for Gate.io text/audit identification
  - DD guards (max daily loss $10 in test phase, max 3 open in v6.1)

Differences from WeexExecutor:
  - Uses Gate.io API (already keys in /opt/scanner/.env)
  - Risk per trade = $1 (test phase, will move to $3 after edge confirmation)
  - Max 3 open (vs 5 weex) — leaves slot for v5 to operate
  - Collision check: skip if Gate.io already has open position from v5 (same symbol)
"""
from __future__ import annotations

import json
import os
import math
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import ccxt


# ---- AWS Secrets Manager ----
AWS_REGION = "eu-central-1"
SECRET_NAME = "gateio-trading-keys"


def _load_gate_keys() -> dict:
    """Pakiet lokalny sluzy do symulacji i testow executora."""
    raise RuntimeError("LOCAL_PAPER_ONLY: odczyt kluczy i AWS wylaczony")


# ---- v6.1 specific config ----
DEFAULT_LEVERAGE = 10
RISK_PER_TRADE_USD = 1.0       # TEST phase
# DD halt disabled in test phase — daily PnL on Gate.io is shared v5+v6.1
# (would trigger false halts on v5 losses). Test phase max strata:
# $1 risk × 3 max open = $3 absolute max if all SL.
MAX_DAILY_DD_USD = 999.0       # effectively disabled; re-enable after edge confirm
MAX_OPEN_POSITIONS_V61 = 3     # leave room for v5 (which uses up to 5)
MAX_PYRAMID_PER_SYMBOL = 1     # NO pyramid in test phase
MIN_NOTIONAL_USDT = 5.0
SL_BUFFER_ATR_MULT = 0.5
CLIENT_OID_PREFIX = "t-v61-"
# 2026-07-12: default OFF — 3 rownolegle nogi SOL LONG zabite jednym dumpem 11.07
# (piramidowanie tej samej idei = skorelowana strata; brief FABLE5 §5: "brak pyramidingu")
ALLOW_SAME_SIDE_ADD = os.getenv("V61_ALLOW_SAME_SIDE_ADD", "0") == "1"
SAME_SIDE_ADD_COOLDOWN_SEC = int(float(os.getenv("V61_SAME_SIDE_ADD_COOLDOWN_HOURS", "6")) * 3600)
# 2026-07-12: po SL na symbolu+kierunku nie wchodzimy ponownie przez 24h
# (10-11.07: re-entry SOL LONG po drodze do 3 stopow na tej samej idei)
SL_COOLDOWN_SEC = int(float(os.getenv("V61_SL_COOLDOWN_HOURS", "24")) * 3600)
# 2026-07-12: TP1 czesciowy + break-even (wariant B z backtest_v6_tp1be):
# TP1 = +1R zamyka 50%, potem SL reszty -> entry (BE). 0/6 SL w realu 10-11.07
# bez zadnej czesciowej realizacji uzasadnia domyslne wlaczenie.
TP1_ENABLE = os.getenv("V61_TP1_ENABLE", "1") == "1"
TP1_R_MULT = float(os.getenv("V61_TP1_R", "1.0"))
TP1_FRACTION = float(os.getenv("V61_TP1_FRACTION", "0.5"))
STATE_PATH = Path(os.getenv("V61_STATE_PATH", "/opt/scanner/state/v61_gate_state.json"))


@dataclass
class GateExecResult:
    success: bool
    symbol: str
    side: str
    planned_entry_price: float = 0.0
    quote_price: float = 0.0
    entry_price: float = 0.0
    sl_price: float = 0.0
    tp_price: float = 0.0
    tp1_price: float = 0.0
    tp1_order_id: str = ""
    tp1_contracts: float = 0.0
    tp2_contracts: float = 0.0
    contracts: float = 0.0
    margin_used: float = 0.0
    notional: float = 0.0
    actual_rr: float = 0.0
    actual_risk_usd: float = 0.0
    fill_price_source: str = ""
    entry_order_id: str = ""
    sl_order_id: str = ""
    tp_order_id: str = ""
    error: str = ""
    timestamp: str = ""
    skip_reason: str = ""


class GateV61Executor:
    """Real trades on Gate.io for v6.1, separated from v5 of-scalper logic."""

    def __init__(
        self,
        leverage: int = DEFAULT_LEVERAGE,
        risk_per_trade: float = RISK_PER_TRADE_USD,
        max_daily_dd: float = MAX_DAILY_DD_USD,
        max_open: int = MAX_OPEN_POSITIONS_V61,
        max_pyramid: int = MAX_PYRAMID_PER_SYMBOL,
        count_mode: str = "account",
        pnl_mode: str = "account",
        open_count_provider=None,
        daily_pnl_provider=None,
    ):
        """count_mode / pnl_mode (2026-07-12, decyzja Daniela: limity per system):
          - "account": legacy — licz WSZYSTKIE pozycje / PnL z account book (wspolne)
          - "managed_legs" / "system_state": licz tylko nogi tego systemu ze state file
          - provider: dowolny callable (mostek shadow podaje liczniki swojego stanu)
        Kolizja per-symbol ZAWSZE globalna (Gate one-way merguje pozycje na symbolu).
        """
        self.leverage = leverage
        self.risk_per_trade = risk_per_trade
        self.max_daily_dd = max_daily_dd
        self.max_open = max_open
        self.max_pyramid = max_pyramid
        self.count_mode = count_mode
        self.pnl_mode = pnl_mode
        self.open_count_provider = open_count_provider
        self.daily_pnl_provider = daily_pnl_provider

        # Load keys from AWS Secrets Manager (shared with v5 of-scalper)
        try:
            keys = _load_gate_keys()
            self.api_key = keys["api_key"]
            self.api_secret = keys["api_secret"]
        except Exception as e:
            print(f"[gate_v61] failed to load keys from Secrets Manager: {e}")
            self.api_key = ""
            self.api_secret = ""

        cfg: dict = {
            "options": {"defaultType": "swap"},
            "enableRateLimit": True,
        }
        if self.api_key:
            cfg["apiKey"] = self.api_key
            cfg["secret"] = self.api_secret

        self.ex = ccxt.gateio(cfg)
        self._leverage_set: set[str] = set()

    # ---- Sizing ----
    @staticmethod
    def _amount_step(market: dict) -> float:
        precision_amt = market.get("precision", {}).get("amount")
        if precision_amt is None:
            return 0.0
        try:
            p = int(precision_amt)
            return 10 ** -p
        except (ValueError, TypeError):
            return float(precision_amt)

    def calc_contracts(self, entry: float, sl: float, market: dict) -> tuple[float, float, float]:
        risk_per_unit = abs(entry - sl)
        if risk_per_unit <= 0:
            raise ValueError("zero SL distance")
        contract_size = float(market.get("contractSize") or 1.0)
        raw_tokens = self.risk_per_trade / risk_per_unit
        contracts = raw_tokens / contract_size
        step = self._amount_step(market)
        if step > 0:
            contracts = math.floor(contracts / step) * step
        notional = contracts * contract_size * entry
        if notional < MIN_NOTIONAL_USDT:
            raise ValueError(f"notional {notional:.2f} < min {MIN_NOTIONAL_USDT}")
        margin = notional / self.leverage
        return contracts, margin, notional

    def split_tp1_contracts(self, contracts: float, entry: float, market: dict) -> tuple[float, float]:
        """Split total contracts into (tp1_part, tp2_part) for partial take-profit.

        Returns (0.0, contracts) when the split is infeasible (below amount step
        or either part under exchange min notional) -> caller falls back to
        single-TP behaviour.
        """
        if not TP1_ENABLE or not (0.0 < TP1_FRACTION < 1.0):
            return 0.0, contracts
        contract_size = float(market.get("contractSize") or 1.0)
        step = self._amount_step(market)
        tp1_part = contracts * TP1_FRACTION
        if step > 0:
            tp1_part = math.floor(tp1_part / step) * step
        tp2_part = contracts - tp1_part
        if tp1_part <= 0 or tp2_part <= 0:
            return 0.0, contracts
        if (tp1_part * contract_size * entry) < MIN_NOTIONAL_USDT:
            return 0.0, contracts
        if (tp2_part * contract_size * entry) < MIN_NOTIONAL_USDT:
            return 0.0, contracts
        return tp1_part, tp2_part

    # ---- Setup ----
    def ensure_leverage(self, symbol: str) -> None:
        if symbol in self._leverage_set:
            return
        try:
            self.ex.set_leverage(self.leverage, symbol)
        except Exception as e:
            print(f"[gate_v61] set_leverage warn: {e}")
        self._leverage_set.add(symbol)

    # ---- Guards ----
    def get_open_position_side(self, symbol: str) -> Optional[str]:
        """Return normalized open side for this symbol: long/short/None."""
        try:
            pos = self.ex.fetch_positions([symbol]) or []
            for p in pos:
                if float(p.get("contracts") or 0) <= 0:
                    continue
                side = (p.get("side") or "").lower()
                if side in ("long", "short"):
                    return side
                info = p.get("info") or {}
                raw_size = info.get("size") or info.get("contracts")
                try:
                    size = float(raw_size)
                    if size > 0:
                        return "long"
                    if size < 0:
                        return "short"
                except (TypeError, ValueError):
                    pass
                return "open"
        except Exception as e:
            print(f"[gate_v61] fetch_positions(one) warn: {e}")
            return "unknown"
        return None

    def has_v5_position(self, symbol: str) -> bool:
        """Check if there's an existing position on this symbol (v5 likely owns it)."""
        return self.get_open_position_side(symbol) is not None

    def open_positions_count_v61(self) -> int:
        """Count v6.1 open positions only (by tagged client_oid).

        Since Gate.io doesn't expose client_oid in fetch_positions, we track via local state file.
        Conservative approach: count ALL positions and respect both v5+v61 cap.
        """
        try:
            pos = self.ex.fetch_positions() or []
            return sum(1 for p in pos if (p.get("contracts") or 0) > 0)
        except Exception as e:
            print(f"[gate_v61] fetch_positions warn: {e}")
            return 99  # safe fail: refuse new positions

    def daily_pnl_usd(self) -> Optional[float]:
        """Sum realized PnL today from Gate.io account book."""
        try:
            start_today = int(datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
            r = self.ex.privateFuturesGetSettleAccountBook({"settle": "usdt", "limit": 200})
            pnl = 0.0
            for entry in r:
                if int(entry["time"]) < start_today:
                    continue
                if entry["type"] in ("pnl", "fee", "fund"):
                    pnl += float(entry["change"])
            return pnl
        except Exception as e:
            print(f"[gate_v61] daily_pnl warn: {e}")
            return None

    def _load_state(self) -> dict:
        try:
            if STATE_PATH.exists():
                return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[gate_v61] state load warn: {e}")
        return {"entries": {}, "legs": {}}

    def _save_state(self, state: dict) -> None:
        try:
            STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
        except Exception as e:
            print(f"[gate_v61] state save warn: {e}")

    def _entry_key(self, symbol: str, desired_side: str) -> str:
        return f"{symbol}|{desired_side}"

    def _same_side_add_recent(self, symbol: str, desired_side: str) -> bool:
        state = self._load_state()
        entry = state.get("entries", {}).get(self._entry_key(symbol, desired_side), {})
        last_ts = float(entry.get("ts", 0) or 0)
        return (time.time() - last_ts) < SAME_SIDE_ADD_COOLDOWN_SEC

    def _mark_entry(self, symbol: str, desired_side: str) -> None:
        state = self._load_state()
        state.setdefault("entries", {})[self._entry_key(symbol, desired_side)] = {
            "ts": time.time(),
            "iso": datetime.now(timezone.utc).isoformat(),
        }
        self._save_state(state)

    def _record_managed_leg(self, result: GateExecResult, desired_side: str) -> None:
        if not result.entry_order_id:
            return
        state = self._load_state()
        state.setdefault("legs", {})[result.entry_order_id] = {
            "status": "open",
            "symbol": result.symbol,
            "side": desired_side,
            "entry_price": result.entry_price,
            "original_sl_price": result.sl_price,
            "sl_price": result.sl_price,
            "tp_price": result.tp_price,
            "contracts": result.contracts,
            "sl_order_id": result.sl_order_id,
            "tp_order_id": result.tp_order_id,
            "tp1_order_id": result.tp1_order_id,
            "tp1_price": result.tp1_price,
            "tp1_contracts": result.tp1_contracts,
            "tp2_contracts": result.tp2_contracts,
            "tp1_filled": False,
            "be_moved": False,
            "risk_usd": float(result.actual_risk_usd or 0.0),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save_state(state)

    def open_managed_legs_count(self) -> int:
        """Liczba OTWARTYCH nog TEGO systemu (state file), nie calego konta."""
        state = self._load_state()
        return sum(1 for leg in state.get("legs", {}).values() if leg.get("status") == "open")

    def system_daily_realized(self) -> float:
        """Dzienny zrealizowany PnL TEGO systemu (estymaty z zamkniec nog)."""
        state = self._load_state()
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return float(state.get("realized", {}).get(day, 0.0) or 0.0)

    def _add_realized(self, state: dict, pnl: float) -> None:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        realized = state.setdefault("realized", {})
        realized[day] = float(realized.get(day, 0.0) or 0.0) + float(pnl)

    @staticmethod
    def _estimate_leg_pnl(leg: dict, exit_price: float) -> Optional[float]:
        """Estymata USD PnL nogi przy wyjsciu exit_price (bez fee — do guardu DD).

        unit = USD na 1.0 ruchu ceny dla PELNEJ nogi; czesc TP1 rozliczona osobno.
        """
        try:
            entry = float(leg["entry_price"])
            original_sl = float(leg["original_sl_price"])
            risk_usd = float(leg.get("risk_usd") or 0)
            if risk_usd <= 0 or abs(entry - original_sl) <= 0:
                return None
            unit = risk_usd / abs(entry - original_sl)
            sign = 1.0 if leg.get("side") == "long" else -1.0
            pnl = 0.0
            rest_frac = 1.0
            if leg.get("tp1_filled"):
                contracts = float(leg.get("contracts") or 0)
                tp1_contracts = float(leg.get("tp1_contracts") or 0)
                frac1 = tp1_contracts / contracts if contracts > 0 else 0.0
                pnl += sign * (float(leg["tp1_price"]) - entry) * unit * frac1
                rest_frac = 1.0 - frac1
            pnl += sign * (float(exit_price) - entry) * unit * rest_frac
            return pnl
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            return None

    def _mark_sl_cooldown(self, state: dict, symbol: str, side: str) -> None:
        state.setdefault("sl_cooldown", {})[self._entry_key(symbol, side)] = {
            "ts": time.time(),
            "iso": datetime.now(timezone.utc).isoformat(),
        }

    def _sl_cooldown_active(self, symbol: str, desired_side: str) -> float:
        """Return remaining cooldown hours (0 when clear)."""
        state = self._load_state()
        entry = state.get("sl_cooldown", {}).get(self._entry_key(symbol, desired_side), {})
        last_ts = float(entry.get("ts", 0) or 0)
        remaining = SL_COOLDOWN_SEC - (time.time() - last_ts)
        return max(0.0, remaining / 3600)

    def _fetch_order_status(self, order_id: str, symbol: str, trigger: bool = False) -> str:
        if not order_id:
            return "missing"
        try:
            order = self.ex.fetch_order(order_id, symbol, {"trigger": True} if trigger else {})
        except Exception as e:
            print(f"[gate_v61] order status warn ({'trigger' if trigger else 'regular'}): {e}")
            return "unknown"

        info = order.get("info") or {}
        values = [order.get("status"), info.get("finish_as"), info.get("status")]
        normalized = [str(value or "").lower() for value in values]
        if any(value in ("closed", "filled", "succeeded") for value in normalized):
            return "closed"
        if any(value in ("canceled", "cancelled", "expired", "rejected", "failed") for value in normalized):
            return "canceled"
        if any(value in ("open", "pending", "active") for value in normalized):
            return "open"
        return "unknown"

    def _cancel_order_safe(self, order_id: str, symbol: str, trigger: bool = False) -> tuple[bool, str]:
        if not order_id:
            return True, "missing"
        try:
            self.ex.cancel_order(order_id, symbol, {"trigger": True} if trigger else {})
            return True, "canceled"
        except Exception as e:
            return False, str(e)

    def manage_open_legs(self) -> list[dict]:
        """Move future system-created legs to BE at +1R and reconcile brackets.

        Only legs written by `_record_managed_leg` are touched. Positions that
        predate this code are intentionally outside the manager's scope.
        """
        state = self._load_state()
        legs = state.setdefault("legs", {})
        events: list[dict] = []
        changed = False

        for leg_id, leg in legs.items():
            if leg.get("status") != "open":
                continue
            symbol = str(leg.get("symbol") or "")
            side = str(leg.get("side") or "")
            sl_order_id = str(leg.get("sl_order_id") or "")
            tp_order_id = str(leg.get("tp_order_id") or "")
            if not symbol or side not in ("long", "short"):
                leg["status"] = "invalid_state"
                changed = True
                events.append({"action": "position_manager_error", "leg_id": leg_id, "reason": "invalid_leg_state"})
                continue

            sl_status = self._fetch_order_status(sl_order_id, symbol, trigger=True)
            tp_status = self._fetch_order_status(tp_order_id, symbol, trigger=False)
            tp1_order_id = str(leg.get("tp1_order_id") or "")

            if sl_status == "closed" or tp_status == "closed":
                exit_kind = "sl" if sl_status == "closed" else "tp"
                sibling_id = tp_order_id if exit_kind == "sl" else sl_order_id
                sibling_trigger = exit_kind == "tp"
                sibling_status = tp_status if exit_kind == "sl" else sl_status
                cleanup_ok, cleanup_reason = (True, "not_open")
                if sibling_status == "open":
                    cleanup_ok, cleanup_reason = self._cancel_order_safe(sibling_id, symbol, trigger=sibling_trigger)
                tp1_cleanup_reason = "no_tp1"
                if tp1_order_id and not leg.get("tp1_filled"):
                    tp1_status = self._fetch_order_status(tp1_order_id, symbol, trigger=False)
                    if tp1_status == "open":
                        _, tp1_cleanup_reason = self._cancel_order_safe(tp1_order_id, symbol, trigger=False)
                    else:
                        tp1_cleanup_reason = f"tp1_{tp1_status}"
                if exit_kind == "sl" and not leg.get("be_moved"):
                    # tylko realna strata blokuje re-entry; stop na BE po TP1 to nie przegrana idea
                    self._mark_sl_cooldown(state, symbol, side)
                exit_reason = f"{exit_kind}_filled"
                if exit_kind == "sl" and leg.get("be_moved"):
                    exit_reason = "be_stop_after_tp1" if leg.get("tp1_filled") else "be_stop_filled"
                exit_price = leg.get("sl_price") if exit_kind == "sl" else leg.get("tp_price")
                realized = self._estimate_leg_pnl(leg, float(exit_price or 0))
                if realized is not None:
                    self._add_realized(state, realized)
                leg["status"] = f"closed_{exit_kind}"
                leg["closed_at"] = datetime.now(timezone.utc).isoformat()
                changed = True
                events.append({
                    "action": "position_leg_closed", "leg_id": leg_id, "symbol": symbol,
                    "reason": exit_reason, "sibling_cleanup_ok": cleanup_ok,
                    "sibling_cleanup_reason": cleanup_reason,
                    "tp1_cleanup_reason": tp1_cleanup_reason,
                    "realized_est_usd": round(realized, 4) if realized is not None else None,
                })
                continue

            position_side = self.get_open_position_side(symbol)
            if position_side == "unknown":
                events.append({"action": "position_manager_skip", "leg_id": leg_id, "symbol": symbol, "reason": "position_state_unavailable"})
                continue
            if position_side is None or position_side != side:
                sl_cleanup, sl_reason = self._cancel_order_safe(sl_order_id, symbol, trigger=True) if sl_status == "open" else (True, "not_open")
                tp_cleanup, tp_reason = self._cancel_order_safe(tp_order_id, symbol, trigger=False) if tp_status == "open" else (True, "not_open")
                leg["status"] = "closed_no_matching_position"
                leg["closed_at"] = datetime.now(timezone.utc).isoformat()
                changed = True
                events.append({
                    "action": "position_leg_closed", "leg_id": leg_id, "symbol": symbol,
                    "reason": "no_matching_position", "sl_cleanup_ok": sl_cleanup,
                    "sl_cleanup_reason": sl_reason, "tp_cleanup_ok": tp_cleanup,
                    "tp_cleanup_reason": tp_reason,
                })
                continue

            if leg.get("be_moved"):
                continue
            if sl_status != "open":
                events.append({"action": "position_manager_skip", "leg_id": leg_id, "symbol": symbol, "reason": f"sl_status_{sl_status}"})
                continue

            try:
                entry = float(leg["entry_price"])
                original_sl = float(leg["original_sl_price"])
            except (KeyError, TypeError, ValueError) as e:
                events.append({"action": "position_manager_skip", "leg_id": leg_id, "symbol": symbol, "reason": f"leg_state_unreadable: {e}"})
                continue

            if tp1_order_id:
                # Nogi z TP1: break-even dopiero po FAKTYCZNYM wypelnieniu TP1
                # (zysk czesciowo zrealizowany), nie po samym dotknieciu +1R.
                if not leg.get("tp1_filled"):
                    tp1_status = self._fetch_order_status(tp1_order_id, symbol, trigger=False)
                    if tp1_status != "closed":
                        continue
                    leg["tp1_filled"] = True
                    changed = True
                    events.append({
                        "action": "position_tp1_filled", "leg_id": leg_id, "symbol": symbol,
                        "side": side, "tp1_price": leg.get("tp1_price"),
                        "tp1_contracts": leg.get("tp1_contracts"),
                    })
                # TP1 i przesuniecie SL to dwa osobne zdarzenia. Ponawiaj BE
                # po bledzie API, dopoki be_moved nie zostanie potwierdzone.
                contracts = float(leg.get("tp2_contracts") or leg.get("contracts") or 0)
                if contracts <= 0:
                    events.append({"action": "position_manager_error", "leg_id": leg_id, "symbol": symbol, "reason": "tp1_filled_but_no_remaining_contracts"})
                    continue
                one_r = float(leg.get("tp1_price") or 0)
                current = one_r  # BE trigger = fill TP1, nie odczyt tickera
            else:
                # Nogi legacy (bez TP1): stare zachowanie — BE gdy cena osiagnie +1R
                try:
                    ticker = self.ex.fetch_ticker(symbol)
                    current = float(ticker.get("last") or ticker.get("close") or 0)
                    contracts = float(leg["contracts"])
                except Exception as e:
                    events.append({"action": "position_manager_skip", "leg_id": leg_id, "symbol": symbol, "reason": f"market_state_unavailable: {e}"})
                    continue

                one_r = entry + (entry - original_sl) if side == "long" else entry - (original_sl - entry)
                reached_be = current >= one_r if side == "long" else current <= one_r
                if not reached_be:
                    continue

            close_side = "sell" if side == "long" else "buy"
            client_oid = f"{CLIENT_OID_PREFIX}be-{int(time.time())}-{symbol.split('/')[0]}"
            try:
                new_sl = self.ex.create_order(
                    symbol=symbol, type="market", side=close_side, amount=contracts,
                    params={"stopLossPrice": entry, "reduceOnly": True, "text": client_oid[:30]},
                )
                new_sl_id = str(new_sl.get("id", "") or "")
                if not new_sl_id:
                    raise RuntimeError("new BE stop returned no id")
            except Exception as e:
                events.append({"action": "position_manager_error", "leg_id": leg_id, "symbol": symbol, "reason": f"be_attach_fail: {e}"})
                continue

            old_cancel_ok, old_cancel_reason = self._cancel_order_safe(sl_order_id, symbol, trigger=True)
            if not old_cancel_ok:
                rollback_ok, rollback_reason = self._cancel_order_safe(new_sl_id, symbol, trigger=True)
                if not rollback_ok:
                    leg["status"] = "manual_attention"
                    leg["extra_sl_order_id"] = new_sl_id
                    changed = True
                events.append({
                    "action": "position_manager_error", "leg_id": leg_id, "symbol": symbol,
                    "reason": f"old_sl_cancel_fail: {old_cancel_reason}",
                    "new_sl_rollback_ok": rollback_ok, "new_sl_rollback_reason": rollback_reason,
                })
                continue

            leg["sl_order_id"] = new_sl_id
            leg["sl_price"] = entry
            leg["be_moved"] = True
            leg["be_moved_at"] = datetime.now(timezone.utc).isoformat()
            changed = True
            events.append({
                "action": "position_break_even", "leg_id": leg_id, "symbol": symbol,
                "side": side, "entry": entry, "trigger_1r": one_r, "observed_price": current,
                "old_sl_cancel_reason": old_cancel_reason,
            })

        if changed:
            self._save_state(state)
        return events

    def guards_ok(self, symbol: str, desired_side: Optional[str] = None) -> tuple[bool, str]:
        # 1. Daily DD halt — per system (2026-07-12) lub legacy account-wide
        # (getattr: obiekty tworzone przez __new__ w testach nie maja tych pol)
        pnl_provider = getattr(self, "daily_pnl_provider", None)
        if pnl_provider is not None:
            pnl_today = pnl_provider()
        elif getattr(self, "pnl_mode", "account") == "system_state":
            pnl_today = self.system_daily_realized()
        else:
            pnl_today = self.daily_pnl_usd()
        if pnl_today is None:
            return False, "daily_pnl_unavailable"
        if pnl_today <= -self.max_daily_dd:
            return False, f"daily DD halt: {pnl_today:.2f} <= -{self.max_daily_dd}"
        # 2. SL cooldown: po realnej stracie na symbol+kierunek czekamy V61_SL_COOLDOWN_HOURS
        if desired_side in ("long", "short"):
            remaining_h = self._sl_cooldown_active(symbol, desired_side)
            if remaining_h > 0:
                return False, f"sl_cooldown: {symbol} {desired_side} blocked {remaining_h:.1f}h after stop-loss"
        # 3. Collision: if there's already an open on this symbol → skip (v5 owns)
        existing_side = self.get_open_position_side(symbol)
        if existing_side:
            if desired_side is None:
                return False, f"v5_collision: position already open on {symbol}"
            if existing_side not in ("long", "short"):
                return False, f"v5_collision: unknown open side on {symbol}"
            if existing_side != desired_side:
                return False, f"opposite_position: {existing_side} already open on {symbol}"
            if not ALLOW_SAME_SIDE_ADD:
                return False, f"v5_collision: same-side add disabled on {symbol}"
            if self._same_side_add_recent(symbol, desired_side):
                hours = SAME_SIDE_ADD_COOLDOWN_SEC / 3600
                return False, f"same_side_add_cooldown: {symbol} {desired_side} < {hours:g}h"
            return True, "same_side_add_ok"
        # New symbols, unlike same-side adds, consume a distinct-position slot.
        # Cap liczony per system (managed_legs / provider) lub legacy account-wide.
        count_provider = getattr(self, "open_count_provider", None)
        if count_provider is not None:
            total_open = count_provider()
        elif getattr(self, "count_mode", "account") == "managed_legs":
            total_open = self.open_managed_legs_count()
        else:
            total_open = self.open_positions_count_v61()
        if total_open >= self.max_open:
            return False, f"system_open_cap: {total_open} >= {self.max_open}"
        return True, "ok"

    @staticmethod
    def _rr_at_entry(side: str, entry: float, sl: float, tp: float) -> Optional[float]:
        if side == "buy":
            risk = entry - sl
            reward = tp - entry
        else:
            risk = sl - entry
            reward = entry - tp
        if risk <= 0 or reward <= 0:
            return None
        return reward / risk

    def _resolve_fill_price(self, entry_order: dict, symbol: str, fallback: float) -> tuple[float, str]:
        """Return the best available average fill without failing a safe order."""
        try:
            value = float(entry_order.get("average") or 0)
            if value > 0:
                return value, "create_order.average"
        except (TypeError, ValueError):
            pass

        order_id = str(entry_order.get("id", "") or "")
        if order_id:
            try:
                fetched = self.ex.fetch_order(order_id, symbol)
                for field in ("average", "price"):
                    value = float(fetched.get(field) or 0)
                    if value > 0:
                        return value, f"fetch_order.{field}"
            except Exception as e:
                print(f"[gate_v61] fill lookup warn: {e}")
        try:
            value = float(entry_order.get("price") or 0)
            if value > 0:
                return value, "create_order.price_fallback"
        except (TypeError, ValueError):
            pass
        return fallback, "ticker_fallback"

    # ---- Execute ----
    def place_long(self, symbol: str, sl: float, tp: Optional[float], planned_entry: Optional[float] = None, min_rr: float = 0.0, attach_tp1: bool = True, record_leg: bool = True, client_prefix: str = CLIENT_OID_PREFIX) -> GateExecResult:
        return self._place(symbol, "buy", sl, tp, planned_entry=planned_entry, min_rr=min_rr, attach_tp1=attach_tp1, record_leg=record_leg, client_prefix=client_prefix)

    def place_short(self, symbol: str, sl: float, tp: Optional[float], planned_entry: Optional[float] = None, min_rr: float = 0.0, attach_tp1: bool = True, record_leg: bool = True, client_prefix: str = CLIENT_OID_PREFIX) -> GateExecResult:
        return self._place(symbol, "sell", sl, tp, planned_entry=planned_entry, min_rr=min_rr, attach_tp1=attach_tp1, record_leg=record_leg, client_prefix=client_prefix)

    def _place(self, symbol: str, side: str, sl: float, tp: Optional[float], planned_entry: Optional[float] = None, min_rr: float = 0.0, attach_tp1: bool = True, record_leg: bool = True, client_prefix: str = CLIENT_OID_PREFIX) -> GateExecResult:
        # tp=None -> tryb runner (mostek shadow): entry + SL, wyjscia zarzadza
        # zewnetrzny manager (mirror trailingu z paper trackera), zero TP na gieldzie.
        ts = datetime.now(timezone.utc).isoformat()
        desired_side = "long" if side == "buy" else "short"
        ok, reason = self.guards_ok(symbol, desired_side)
        if not ok:
            return GateExecResult(success=False, symbol=symbol, side=side, error=f"guards_blocked: {reason}", timestamp=ts, skip_reason=reason)

        try:
            self.ex.load_markets()
            market = self.ex.market(symbol)
        except Exception as e:
            return GateExecResult(success=False, symbol=symbol, side=side, error=f"market_load_fail: {e}", timestamp=ts)

        try:
            ticker = self.ex.fetch_ticker(symbol)
            entry = float(ticker.get("last") or ticker.get("close") or 0)
            if entry <= 0:
                return GateExecResult(success=False, symbol=symbol, side=side, error="bad_ticker", timestamp=ts)
        except Exception as e:
            return GateExecResult(success=False, symbol=symbol, side=side, error=f"ticker_fail: {e}", timestamp=ts)

        planned = float(planned_entry or entry)
        sl_valid = sl < entry if side == "buy" else sl > entry
        if not sl_valid:
            return GateExecResult(
                success=False, symbol=symbol, side=side,
                planned_entry_price=planned, quote_price=entry, sl_price=sl,
                error="sl_on_wrong_side_of_price", timestamp=ts,
                skip_reason="invalid_geometry",
            )
        if tp is not None:
            quote_rr = self._rr_at_entry(side, entry, sl, tp)
            if quote_rr is None:
                return GateExecResult(
                    success=False, symbol=symbol, side=side,
                    planned_entry_price=planned, quote_price=entry,
                    sl_price=sl, tp_price=tp,
                    error="invalid_trade_geometry_at_quote", timestamp=ts,
                    skip_reason="invalid_geometry",
                )
            if min_rr > 0 and quote_rr + 1e-9 < min_rr:
                return GateExecResult(
                    success=False, symbol=symbol, side=side,
                    planned_entry_price=planned, quote_price=entry,
                    sl_price=sl, tp_price=tp, actual_rr=quote_rr,
                    error=f"execution_rr_below_min: {quote_rr:.4f} < {min_rr:.4f}",
                    timestamp=ts, skip_reason="execution_rr",
                )

        try:
            contracts, margin, notional = self.calc_contracts(entry, sl, market)
        except Exception as e:
            return GateExecResult(success=False, symbol=symbol, side=side, error=f"sizing_infeasible: {e}", timestamp=ts, skip_reason="sizing")

        self.ensure_leverage(symbol)

        client_oid = f"{client_prefix}{int(time.time())}-{symbol.split('/')[0]}"

        try:
            entry_order = self.ex.create_order(
                symbol=symbol, type="market", side=side, amount=contracts,
                params={"reduceOnly": False, "text": client_oid[:30]},
            )
        except Exception as e:
            return GateExecResult(success=False, symbol=symbol, side=side, error=f"entry_fail: {e}", timestamp=ts)

        fill_entry, fill_source = self._resolve_fill_price(entry_order, symbol, entry)
        actual_rr = self._rr_at_entry(side, fill_entry, sl, tp) if tp is not None else None
        contract_size = float(market.get("contractSize") or 1.0)
        actual_risk_usd = contracts * contract_size * abs(fill_entry - sl)

        result = GateExecResult(
            success=True, symbol=symbol, side=side,
            planned_entry_price=planned, quote_price=entry, entry_price=fill_entry,
            sl_price=sl, tp_price=tp if tp is not None else 0.0,
            contracts=contracts, margin_used=margin, notional=notional,
            actual_rr=float(actual_rr or 0.0), actual_risk_usd=actual_risk_usd,
            fill_price_source=fill_source,
            entry_order_id=str(entry_order.get("id", "")),
            timestamp=ts,
        )

        sl_side = "sell" if side == "buy" else "buy"

        # Market slippage can invalidate RR after the pre-order quote. Close
        # only the freshly added amount rather than keep an off-contract trade.
        if tp is not None and (actual_rr is None or (min_rr > 0 and actual_rr + 1e-9 < min_rr)):
            try:
                self.ex.create_order(
                    symbol=symbol, type="market", side=sl_side, amount=contracts,
                    params={"reduceOnly": True, "text": (client_oid + "-rrabort")[:30]},
                )
                result.success = False
                result.error = f"post_fill_rr_below_min: {float(actual_rr or 0.0):.4f} < {min_rr:.4f} | ENTRY_AUTOCLOSED"
                result.skip_reason = "post_fill_execution_rr"
            except Exception as e:
                result.success = False
                result.error = f"post_fill_rr_invalid | NAKED_POSITION_ABORT_FAILED: {e}"
            return result

        sl_ok = False
        try:
            # 2026-07-06 FIX (code 1015 AUTO_INVALID_PARAM_PRICE): ccxt gate builds a
            # conditional order; for a market-executed stop it requires type=="market"
            # so initial.price is set to "0". Using type="stop_market" fell into the
            # limit branch with price=None -> "invalid argument: initial.price" -> every
            # entry auto-closed with fee bleed. Correct unified param = stopLossPrice
            # (ccxt derives trigger rule/direction from sl_side automatically).
            sl_order = self.ex.create_order(
                symbol=symbol, type="market", side=sl_side, amount=contracts,
                params={"stopLossPrice": sl, "reduceOnly": True, "text": (client_oid + "-sl")[:30]},
            )
            result.sl_order_id = str(sl_order.get("id", ""))
            sl_ok = bool(result.sl_order_id)
        except Exception as e:
            result.error = f"sl_attach_fail: {e}"

        # SAFETY (2026-06-30): NEVER hold a naked real-money position.
        # If SL did not attach, immediately market-close the just-filled entry and fail the trade.
        if not sl_ok:
            try:
                self.ex.create_order(
                    symbol=symbol, type="market", side=sl_side, amount=contracts,
                    params={"reduceOnly": True, "text": (client_oid + "-abort")[:30]},
                )
                result.success = False
                result.error = (result.error + " | ENTRY_AUTOCLOSED_NO_SL").strip(" |")
            except Exception as e2:
                result.success = False
                result.error = (result.error + f" | NAKED_POSITION_ABORT_FAILED: {e2}").strip(" |")
            return result

        self._mark_entry(symbol, desired_side)

        if tp is None:
            # Tryb runner: entry + SL, bez TP na gieldzie. Wyjscia (trailing/timeout)
            # zarzadza wolajacy (mostek shadow) — leg NIE trafia do managera v6.4.
            if record_leg:
                self._record_managed_leg(result, desired_side)
            return result

        # TP1 partial (wariant B z backtest_v6_tp1be): TP1 = entry +/- TP1_R_MULT * 1R
        # zamyka TP1_FRACTION pozycji; reszta celuje w target strukturalny (TP2).
        # Po fillu TP1 manager przesuwa SL reszty na entry (BE).
        tp1_amt, tp2_amt = (self.split_tp1_contracts(contracts, fill_entry, market) if attach_tp1 else (0.0, contracts))
        risk_per_unit = abs(fill_entry - sl)
        if tp1_amt > 0 and risk_per_unit > 0:
            tp1_price = (
                fill_entry + risk_per_unit * TP1_R_MULT
                if side == "buy"
                else fill_entry - risk_per_unit * TP1_R_MULT
            )
            tp1_price = float(self.ex.price_to_precision(symbol, tp1_price))
            try:
                tp1_order = self.ex.create_order(
                    symbol=symbol, type="limit", side=sl_side, amount=tp1_amt, price=tp1_price,
                    params={"reduceOnly": True, "text": (client_oid + "-tp1")[:30]},
                )
                result.tp1_order_id = str(tp1_order.get("id", ""))
                result.tp1_price = tp1_price
                result.tp1_contracts = tp1_amt
                result.tp2_contracts = tp2_amt
            except Exception as e:
                result.error = (result.error + " | tp1_attach_fail: " + str(e)).strip(" |")
                tp1_amt, tp2_amt = 0.0, contracts

        tp_amount = tp2_amt if result.tp1_order_id else contracts
        try:
            tp_order = self.ex.create_order(
                symbol=symbol, type="limit", side=sl_side, amount=tp_amount, price=tp,
                params={"reduceOnly": True, "text": (client_oid + "-tp")[:30]},
            )
            result.tp_order_id = str(tp_order.get("id", ""))
        except Exception as e:
            result.error = (result.error + " | tp_attach_fail: " + str(e)).strip(" |")

        if record_leg:
            self._record_managed_leg(result, desired_side)
        return result


def quickcheck() -> None:
    ex = GateV61Executor()
    print(f"Gate.io v6.1 executor — quickcheck")
    if not ex.api_key:
        print("⚠️  no GATE_API_KEY in env — public only")
        ticker = ex.ex.fetch_ticker("PENDLE/USDT:USDT")
        print(f"  PENDLE last: {ticker['last']}")
        return
    bal = ex.ex.fetch_balance({"type": "swap"})
    usdt = bal.get("USDT", {})
    print(f"USDT free: {usdt.get('free')}")
    print(f"USDT total: {usdt.get('total')}")
    n = ex.open_positions_count_v61()
    print(f"Open positions (v5+v61 combined): {n}")
    pnl = ex.daily_pnl_usd()
    if pnl is None:
        print("Today realized PnL: unavailable")
    else:
        print(f"Today realized PnL: ${pnl:.4f}")


if __name__ == "__main__":
    quickcheck()
