"""Natywny Gate order-flow writer dla dynamicznego koszyka.

Proces subskrybuje publiczny kanał ``futures.trades`` tylko dla symboli, które
realny skaner oznaczył jako bliskie aktywnej strefy. Dzięki temu szeroki universe
nie oznacza odbierania strumienia transakcji ze wszystkich rynków Gate.

Rozmiar tradu Gate jest liczbą kontraktów, dlatego notional uwzględnia
``quanto_multiplier`` zapisany w stanie universe. Metryki zawierają również
znormalizowane CVD i whale-flow, użyteczne zarówno dla BTC, jak i mniejszych altów.
"""
from __future__ import annotations

import asyncio
import json
import os
import signal
import sys
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

try:
    import websockets
except ImportError:  # testy czystej logiki nie wymagają klienta WS
    websockets = None

from v6_zones.market_universe import DEFAULT_STATE_PATH, load_orderflow_watch


# ---- Config ----
GATE_WS_URL = os.getenv("GATE_OF_WS_URL", "wss://fx-ws.gateio.ws/v4/ws/usdt")
UNIVERSE_STATE_PATH = Path(os.getenv("V61_UNIVERSE_STATE_PATH", str(DEFAULT_STATE_PATH)))
OUT_DIR = Path(os.getenv("V61_OF_STATE_DIR", "/opt/scanner/state/of_live"))
DUMP_INTERVAL_SEC = int(os.getenv("V61_OF_DUMP_INTERVAL_SEC", "15"))
SUBSCRIPTION_REFRESH_SEC = int(os.getenv("V61_OF_SUB_REFRESH_SEC", "5"))
SUBSCRIPTION_CHUNK = int(os.getenv("V61_OF_SUB_CHUNK", "20"))
KEEP_RECENT_TRADES = int(os.getenv("V61_OF_KEEP_TRADES", "20000"))
KEEP_BARS_FOOTPRINT = 60
MIN_WHALE_NOTIONAL_USDT = float(os.getenv("V61_OF_MIN_WHALE_USDT", "5000"))


# ---- Per-symbol state ----
class SymbolState:
    def __init__(self, symbol: str, contract: str | None = None, contract_size: float = 1.0):
        self.symbol = symbol.upper().replace("_USDT", "").replace("USDT", "")
        self.contract = (contract or f"{self.symbol}_USDT").upper()
        self.contract_size = max(float(contract_size or 1.0), 1e-12)
        self.recent_trades: deque = deque(maxlen=KEEP_RECENT_TRADES)
        self.cumulative_cvd: float = 0.0
        self.session_start_ts: int = int(time.time() * 1000)
        self.fp_bars: deque = deque(maxlen=KEEP_BARS_FOOTPRINT)
        self.fp_current: dict | None = None  # in-progress 1-min footprint
        self.last_price: float = 0.0
        self.last_trade_ts: int = 0
        self.connection_ok: bool = False

    def record_trade(self, ts_ms: int, price: float, qty: float, side: str):
        # side: "buy" or "sell" (taker direction)
        notional = price * qty
        self.recent_trades.append({"ts": ts_ms, "price": price, "qty": qty, "notional": notional, "side": side})
        self.last_price = price
        self.last_trade_ts = ts_ms

        # Build 1-min footprint
        bar_open_ms = (ts_ms // 60_000) * 60_000
        if self.fp_current and self.fp_current["ts_open"] != bar_open_ms:
            self._close_fp_bar()
        if not self.fp_current:
            self.fp_current = {
                "ts_open": bar_open_ms,
                "open": price, "high": price, "low": price, "close": price,
                "buy_vol": 0.0, "sell_vol": 0.0, "n_trades": 0,
                "per_price": defaultdict(lambda: {"buy": 0.0, "sell": 0.0}),
                "largest_trade_usdt": 0.0, "largest_trade_side": "",
            }
        c = self.fp_current
        c["high"] = max(c["high"], price)
        c["low"] = min(c["low"], price)
        c["close"] = price
        c["n_trades"] += 1
        c[f"{side}_vol"] += notional
        # bucket: 0.1% of price for low caps, depending on price magnitude
        bucket = round(price, 4 if price < 10 else 2)
        c["per_price"][bucket][side] += notional
        if notional > c["largest_trade_usdt"]:
            c["largest_trade_usdt"] = notional
            c["largest_trade_side"] = side

    def record_gate_trade(self, ts_ms: int, price: float, signed_contracts: float) -> None:
        """Konwertuje kontrakty Gate na ilość bazową i zachowuje stronę takera."""
        side = "buy" if signed_contracts > 0 else "sell"
        base_qty = abs(signed_contracts) * self.contract_size
        if ts_ms > 0 and price > 0 and base_qty > 0:
            self.record_trade(ts_ms, price, base_qty, side)

    def _close_fp_bar(self):
        c = self.fp_current
        if not c:
            return
        per_price = {p: dict(s) for p, s in c["per_price"].items()}
        # Imbalances (3:1 skew)
        imbalances = []
        for p, s in per_price.items():
            b, sl = s["buy"], s["sell"]
            if b > 0 and sl > 0:
                if b >= 3 * sl:
                    imbalances.append({"price": p, "side": "buy", "ratio": round(b / sl, 2)})
                elif sl >= 3 * b:
                    imbalances.append({"price": p, "side": "sell", "ratio": round(sl / b, 2)})
            elif b > 0 and sl == 0:
                imbalances.append({"price": p, "side": "buy", "ratio": 999})
            elif sl > 0 and b == 0:
                imbalances.append({"price": p, "side": "sell", "ratio": 999})
        # POC
        if per_price:
            poc = max(per_price.items(), key=lambda x: x[1]["buy"] + x[1]["sell"])[0]
        else:
            poc = c["close"]
        bar = {
            "ts_open": c["ts_open"],
            "open": c["open"], "high": c["high"], "low": c["low"], "close": c["close"],
            "buy_vol": c["buy_vol"], "sell_vol": c["sell_vol"],
            "delta": c["buy_vol"] - c["sell_vol"],
            "n_trades": c["n_trades"],
            "poc": poc,
            "imbalances": imbalances,
            "largest_trade_usdt": c["largest_trade_usdt"],
            "largest_trade_side": c["largest_trade_side"],
        }
        self.cumulative_cvd += bar["delta"]
        self.fp_bars.append(bar)
        self.fp_current = None

    def snapshot(self) -> dict:
        """Compute aggregated OF state across last 5m / 15m / 60m windows."""
        now_ms = int(time.time() * 1000)
        notionals = sorted(t["notional"] for t in self.recent_trades)
        if len(notionals) >= 20:
            p95_idx = int((len(notionals) - 1) * 0.95)
            whale_threshold = max(MIN_WHALE_NOTIONAL_USDT, notionals[p95_idx])
        else:
            whale_threshold = MIN_WHALE_NOTIONAL_USDT

        def window_stats(window_ms: int) -> dict:
            cutoff = now_ms - window_ms
            trades = [t for t in self.recent_trades if t["ts"] >= cutoff]
            if not trades:
                return {
                    "trades": 0, "vol": 0.0, "cvd": 0.0, "cvd_ratio": 0.0,
                    "taker_buy_ratio": 0.0, "whale_buy": 0.0, "whale_sell": 0.0,
                    "whale_count": 0, "whale_net": 0.0, "whale_net_ratio": 0.0,
                }
            total_vol = sum(t["notional"] for t in trades)
            buy_vol = sum(t["notional"] for t in trades if t["side"] == "buy")
            sell_vol = total_vol - buy_vol
            cvd = buy_vol - sell_vol
            taker_buy_ratio = (buy_vol / total_vol) if total_vol > 0 else 0
            whale_buy = sum(t["notional"] for t in trades if t["side"] == "buy" and t["notional"] >= whale_threshold)
            whale_sell = sum(t["notional"] for t in trades if t["side"] == "sell" and t["notional"] >= whale_threshold)
            whale_count = sum(1 for t in trades if t["notional"] >= whale_threshold)
            whale_total = whale_buy + whale_sell
            return {
                "trades": len(trades),
                "vol": round(total_vol, 2),
                "cvd": round(cvd, 2),
                "cvd_ratio": round(cvd / total_vol, 4) if total_vol > 0 else 0.0,
                "taker_buy_ratio": round(taker_buy_ratio, 4),
                "whale_buy": round(whale_buy, 2),
                "whale_sell": round(whale_sell, 2),
                "whale_count": whale_count,
                "whale_net": round(whale_buy - whale_sell, 2),
                "whale_net_ratio": round((whale_buy - whale_sell) / whale_total, 4) if whale_total > 0 else 0.0,
            }

        last_bars = list(self.fp_bars)[-5:]
        last_60s = [t for t in self.recent_trades if t["ts"] >= now_ms - 60_000]
        if last_60s:
            total_60s = sum(t["notional"] for t in last_60s)
            buy_60s = sum(t["notional"] for t in last_60s if t["side"] == "buy")
            aggressive_flow = round(buy_60s / total_60s, 4) if total_60s > 0 else 0.0
        else:
            aggressive_flow = 0.0

        of_5m = window_stats(5 * 60_000)
        of_15m = window_stats(15 * 60_000)
        of_60m = window_stats(60 * 60_000)
        if last_bars:
            high_5 = max(b["high"] for b in last_bars)
            low_5 = min(b["low"] for b in last_bars)
            range_pct = (high_5 - low_5) / max(self.last_price, 1e-12) * 100
            absorption = round(abs(of_5m["cvd_ratio"]) / max(range_pct, 0.05), 3)
        else:
            absorption = 0.0

        return {
            "symbol": self.symbol,
            "contract": self.contract,
            "source": "gate_futures_trades",
            "contract_size": self.contract_size,
            "ts": datetime.now(timezone.utc).isoformat(),
            "ts_ms": now_ms,
            "freshness_sec": round((now_ms - self.last_trade_ts) / 1000, 1) if self.last_trade_ts else 9999,
            "connection_ok": self.connection_ok,
            "last_price": self.last_price,
            "session_cvd": round(self.cumulative_cvd, 2),
            "session_age_h": round((now_ms - self.session_start_ts) / 3600_000, 2),
            "whale_threshold_usdt": round(whale_threshold, 2),
            "of_5m": of_5m,
            "of_15m": of_15m,
            "of_60m": of_60m,
            "aggressive_flow_ratio_60s": aggressive_flow,
            "absorption_score_5m": absorption,
            "fp_last_bar": last_bars[-1] if last_bars else None,
            "fp_imbalances_5m": [imb for b in last_bars for imb in b.get("imbalances", [])],
        }


# ---- Gate futures.trades connection, dynamic subscriptions ----
def desired_markets() -> dict[str, dict]:
    rows = load_orderflow_watch(UNIVERSE_STATE_PATH)
    desired: dict[str, dict] = {}
    for row in rows:
        contract = str(row.get("contract") or "").upper()
        symbol = str(row.get("symbol") or "").upper()
        if not contract or not symbol:
            continue
        desired[contract] = {
            "symbol": symbol,
            "contract": contract,
            "contract_size": float(row.get("contract_size") or 1.0),
        }
    return desired


def _chunks(items: list[str], size: int) -> list[list[str]]:
    size = max(1, size)
    return [items[i:i + size] for i in range(0, len(items), size)]


async def sync_subscriptions(ws, states: dict[str, SymbolState], active: set[str]) -> set[str]:
    desired = desired_markets()
    wanted = set(desired)
    removed = sorted(active - wanted)
    added = sorted(wanted - active)

    for chunk in _chunks(removed, SUBSCRIPTION_CHUNK):
        await ws.send(json.dumps({
            "time": int(time.time()), "channel": "futures.trades",
            "event": "unsubscribe", "payload": chunk,
        }))
        for contract in chunk:
            state = states.pop(contract, None)
            if state is not None:
                state.connection_ok = False

    for chunk in _chunks(added, SUBSCRIPTION_CHUNK):
        for contract in chunk:
            row = desired[contract]
            states[contract] = SymbolState(row["symbol"], contract, row["contract_size"])
        await ws.send(json.dumps({
            "time": int(time.time()), "channel": "futures.trades",
            "event": "subscribe", "payload": chunk,
        }))
        for contract in chunk:
            states[contract].connection_ok = True

    if added or removed:
        print(
            f"[gate-of] subscriptions active={len(wanted)} added={len(added)} removed={len(removed)}",
            flush=True,
        )
    return wanted


async def stream_gate(states: dict[str, SymbolState]):
    if websockets is None:
        raise RuntimeError("missing_dependency:websockets")
    backoff = 1
    while True:
        active: set[str] = set()
        try:
            async with websockets.connect(
                GATE_WS_URL,
                ping_interval=20,
                ping_timeout=10,
                close_timeout=5,
                max_size=8 * 1024 * 1024,
            ) as ws:
                backoff = 1
                last_sync = 0.0
                print("[gate-of] websocket connected", flush=True)
                while True:
                    now = time.monotonic()
                    if now - last_sync >= SUBSCRIPTION_REFRESH_SEC:
                        active = await sync_subscriptions(ws, states, active)
                        last_sync = now
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=1.0)
                    except asyncio.TimeoutError:
                        continue
                    try:
                        data = json.loads(msg)
                        if data.get("event") in ("subscribe", "unsubscribe"):
                            if data.get("error"):
                                print(f"[gate-of] subscription error: {data['error']}", flush=True)
                            continue
                        if data.get("channel") != "futures.trades" or data.get("event") != "update":
                            continue
                        trades = data.get("result") or []
                        if isinstance(trades, dict):
                            trades = [trades]
                        for trade in trades:
                            contract = str(trade.get("contract") or "").upper()
                            state = states.get(contract)
                            if not state:
                                continue
                            ts_ms = int(float(trade.get("create_time_ms") or data.get("time_ms") or 0))
                            price = float(trade.get("price") or 0)
                            signed_contracts = float(trade.get("size") or 0)
                            state.connection_ok = True
                            state.record_gate_trade(ts_ms, price, signed_contracts)
                    except Exception as exc:
                        print(f"[gate-of] parse error: {type(exc).__name__}", flush=True)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            for contract in active:
                if contract in states:
                    states[contract].connection_ok = False
            print(f"[gate-of] disconnected: {type(exc).__name__}; retry={backoff}s", flush=True)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)


def atomic_dump(symbol: str, snapshot: dict):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{symbol.upper().replace('USDT', '')}.json"
    tmp_path = out_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(snapshot, default=str), encoding="utf-8")
    for attempt in range(4):
        try:
            tmp_path.replace(out_path)
            break
        except PermissionError:
            if attempt == 3:
                raise
            time.sleep(0.05 * (2 ** attempt))


async def dump_loop(states: dict[str, SymbolState]):
    while True:
        await asyncio.sleep(DUMP_INTERVAL_SEC)
        current_states = list(states.values())
        for st in current_states:
            try:
                snap = st.snapshot()
                atomic_dump(st.symbol, snap)
            except Exception as exc:
                print(f"[{st.symbol}] dump error: {type(exc).__name__}", flush=True)
        ok = sum(1 for state in current_states if state.connection_ok)
        print(
            f"[heartbeat] {datetime.now(timezone.utc).strftime('%H:%M:%S')} "
            f"gate connections {ok}/{len(current_states)}",
            flush=True,
        )


async def main():
    states: dict[str, SymbolState] = {}
    print(f"[of_state_writer] starting (Gate dynamic), output={OUT_DIR}", flush=True)
    tasks = [asyncio.create_task(stream_gate(states))]
    tasks.append(asyncio.create_task(dump_loop(states)))

    # Graceful shutdown
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()

    def shutdown(*_):
        stop.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, shutdown)
        except NotImplementedError:
            pass

    await stop.wait()
    print("[of_state_writer] shutting down", flush=True)
    for t in tasks:
        t.cancel()


if __name__ == "__main__":
    asyncio.run(main())
