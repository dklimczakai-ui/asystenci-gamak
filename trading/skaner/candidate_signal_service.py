"""Candidate Signal Service.

Forward-paper service for candidates that passed initial research.

Current candidate:
- ONDO LONG from funding/OI pressure.

This script does not place orders. It logs candidate signals and updates their
paper outcomes from public Binance futures data.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

import derivatives_backtest_lab as deriv
import strategy_backtest_lab as strat


STATE_DIR = Path(__file__).parents[1] / "materialy" / "raporty" / "candidate_signals"
STATE_PATH = STATE_DIR / "state.json"
EVENTS_PATH = STATE_DIR / "events.jsonl"
FILTERS_PATH = Path(__file__).parents[1] / "materialy" / "raporty" / "candidate_signal_filters.json"


@dataclass
class CandidateSignal:
    id: str
    created_ts: str
    symbol: str
    strategy: str
    strategy_sources: list[str]
    direction: str
    entry: float
    sl: float
    tp: float
    rr: float
    atr_mult: float
    max_hold_bars: int
    status: str = "open"
    outcome: str | None = None
    pnl_r: float | None = None
    closed_ts: str | None = None
    bars_seen: int = 0
    mfe_r: float = 0.0
    mae_r: float = 0.0


def load_state(path: Path) -> dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"signals": []}


def load_filters(path: Path) -> dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"allow": [], "block": []}


def signal_allowed(filters: dict[str, Any], symbol: str, direction: str, strategy: str) -> bool:
    block = filters.get("block") or []
    allow = filters.get("allow") or []

    def match(rule: dict[str, Any]) -> bool:
        if rule.get("symbol") and str(rule["symbol"]).upper() != symbol:
            return False
        if rule.get("direction") and str(rule["direction"]).upper() != direction:
            return False
        if rule.get("strategy") and str(rule["strategy"]) != strategy:
            return False
        return True

    if any(match(rule) for rule in block):
        return False
    if allow:
        return any(match(rule) for rule in allow)
    return True


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def append_event(path: Path, event: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, sort_keys=True) + "\n")


def latest_market(symbol: str) -> pd.DataFrame:
    df = strat.load_history(symbol)
    d = deriv.fetch_derivatives(symbol)
    return deriv.add_derivatives(df, d)


def build_signal_at(df: pd.DataFrame, symbol: str, strategy: str, idx: int) -> CandidateSignal | None:
    if idx < 220:
        return None

    signal = None
    if strategy == "funding_contra":
        signal = deriv.sig_funding_contra(df, idx)
    elif strategy == "oi_funding_trend":
        signal = deriv.sig_oi_funding_trend(df, idx)
    else:
        raise ValueError(f"Unknown strategy: {strategy}")

    if signal != "LONG":
        return None

    bar = df.iloc[idx]
    entry = float(bar["close"])
    atr = float(bar["atr14"])
    if not atr or atr <= 0:
        return None

    atr_mult = 1.0
    rr = 2.0
    max_hold = 12
    risk = atr * atr_mult
    sl = entry - risk
    tp = entry + risk * rr
    created_ts = pd.Timestamp(bar["ts"]).isoformat()
    signal_id = f"{symbol}|{strategy}|LONG|{created_ts}|{round(entry, 6)}"
    return CandidateSignal(
        id=signal_id,
        created_ts=created_ts,
        symbol=symbol,
        strategy=strategy,
        strategy_sources=[strategy],
        direction="LONG",
        entry=entry,
        sl=sl,
        tp=tp,
        rr=rr,
        atr_mult=atr_mult,
        max_hold_bars=max_hold,
    )


def build_signal(df: pd.DataFrame, symbol: str, strategy: str) -> CandidateSignal | None:
    return build_signal_at(df, symbol, strategy, len(df) - 1)


def existing_open_signal(state: dict[str, Any], symbol: str, strategy: str) -> bool:
    for raw in state.get("signals", []):
        if raw.get("status") == "open" and raw.get("symbol") == symbol and raw.get("strategy") == strategy:
            return True
    return False


def existing_signal_id(state: dict[str, Any], signal_id: str) -> bool:
    return any(raw.get("id") == signal_id for raw in state.get("signals", []))


def merge_duplicate_bar_signal(state: dict[str, Any], sig: CandidateSignal) -> bool:
    for raw in state.get("signals", []):
        same_bar = raw.get("created_ts") == sig.created_ts
        same_market = raw.get("symbol") == sig.symbol and raw.get("direction") == sig.direction
        if same_bar and same_market:
            sources = set(raw.get("strategy_sources") or [raw.get("strategy")])
            sources.update(sig.strategy_sources)
            raw["strategy_sources"] = sorted(s for s in sources if s)
            raw["strategy"] = "+".join(raw["strategy_sources"])
            raw["id"] = f"{raw['symbol']}|{raw['strategy']}|{raw['direction']}|{raw['created_ts']}|{round(float(raw['entry']), 6)}"
            return True
    return False


def update_outcomes(state: dict[str, Any], symbol_to_df: dict[str, pd.DataFrame], fee_r: float) -> list[dict[str, Any]]:
    events = []
    for raw in state.get("signals", []):
        if raw.get("status") != "open":
            continue
        symbol = raw["symbol"]
        df = symbol_to_df.get(symbol)
        if df is None:
            continue

        created = pd.Timestamp(raw["created_ts"])
        after = df[df["ts"] > created].sort_values("ts")
        if after.empty:
            continue

        entry = float(raw["entry"])
        sl = float(raw["sl"])
        tp = float(raw["tp"])
        risk = abs(entry - sl)
        if risk <= 0:
            continue

        mfe = float(raw.get("mfe_r", 0.0) or 0.0)
        mae = float(raw.get("mae_r", 0.0) or 0.0)
        outcome = None
        pnl_r = None
        closed_ts = None
        bars_seen = 0

        for _, bar in after.head(int(raw["max_hold_bars"])).iterrows():
            bars_seen += 1
            high = float(bar["high"])
            low = float(bar["low"])
            mfe = max(mfe, (high - entry) / risk)
            mae = min(mae, (low - entry) / risk)

            if low <= sl:
                outcome = "SL"
                pnl_r = -1.0 - fee_r
                closed_ts = pd.Timestamp(bar["ts"]).isoformat()
                break
            if high >= tp:
                outcome = "TP"
                pnl_r = float(raw["rr"]) - fee_r
                closed_ts = pd.Timestamp(bar["ts"]).isoformat()
                break

        if outcome is None and len(after) >= int(raw["max_hold_bars"]):
            last = after.head(int(raw["max_hold_bars"])).iloc[-1]
            close = float(last["close"])
            pnl_r = ((close - entry) / risk) - fee_r
            pnl_r = max(-1.0 - fee_r, min(float(raw["rr"]) - fee_r, pnl_r))
            outcome = "TIME"
            closed_ts = pd.Timestamp(last["ts"]).isoformat()

        raw["bars_seen"] = bars_seen
        raw["mfe_r"] = round(mfe, 4)
        raw["mae_r"] = round(mae, 4)
        if outcome is not None:
            raw["status"] = "closed"
            raw["outcome"] = outcome
            raw["pnl_r"] = round(float(pnl_r), 4)
            raw["closed_ts"] = closed_ts
            event = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "action": "candidate_outcome",
                "signal": raw,
            }
            events.append(event)
    return events


def summarize(state: dict[str, Any]) -> dict[str, Any]:
    closed = [s for s in state.get("signals", []) if s.get("status") == "closed"]
    open_sigs = [s for s in state.get("signals", []) if s.get("status") == "open"]
    pnl = [float(s.get("pnl_r") or 0.0) for s in closed]
    wins = [x for x in pnl if x > 0]
    losses = [x for x in pnl if x < 0]
    return {
        "signals": len(state.get("signals", [])),
        "open": len(open_sigs),
        "closed": len(closed),
        "wins": len(wins),
        "losses": len(losses),
        "net_r": round(sum(pnl), 4),
        "avg_r": round(sum(pnl) / len(pnl), 4) if pnl else 0.0,
        "win_rate": round(len(wins) / len(closed) * 100, 2) if closed else 0.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run forward-paper candidate signal service.")
    parser.add_argument("--symbols", default="ONDO")
    parser.add_argument("--strategies", default="funding_contra,oi_funding_trend")
    parser.add_argument("--state", default=str(STATE_PATH))
    parser.add_argument("--events", default=str(EVENTS_PATH))
    parser.add_argument("--fee-r", type=float, default=0.08)
    parser.add_argument("--backfill-bars", type=int, default=0, help="Create historical candidate signals from last N bars")
    parser.add_argument("--filters", default=str(FILTERS_PATH))
    args = parser.parse_args()

    state_path = Path(args.state)
    events_path = Path(args.events)
    state = load_state(state_path)
    filters = load_filters(Path(args.filters))

    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    strategies = [s.strip() for s in args.strategies.split(",") if s.strip()]
    market = {symbol: latest_market(symbol) for symbol in symbols}

    for event in update_outcomes(state, market, args.fee_r):
        append_event(events_path, event)

    if args.backfill_bars > 0:
        for symbol in symbols:
            df = market[symbol]
            start = max(220, len(df) - args.backfill_bars)
            for idx in range(start, len(df)):
                for strategy in strategies:
                    sig = build_signal_at(df, symbol, strategy, idx)
                    if sig is None or existing_signal_id(state, sig.id):
                        continue
                    if not signal_allowed(filters, sig.symbol, sig.direction, sig.strategy):
                        continue
                    if merge_duplicate_bar_signal(state, sig):
                        continue
                    state.setdefault("signals", []).append(asdict(sig))
                    append_event(
                        events_path,
                        {
                            "ts": datetime.now(timezone.utc).isoformat(),
                            "action": "candidate_signal_backfill",
                            "signal": asdict(sig),
                        },
                    )

        for event in update_outcomes(state, market, args.fee_r):
            append_event(events_path, event)

    for symbol in symbols:
        df = market[symbol]
        for strategy in strategies:
            if existing_open_signal(state, symbol, strategy):
                continue
            sig = build_signal(df, symbol, strategy)
            if sig is None:
                continue
            if not signal_allowed(filters, sig.symbol, sig.direction, sig.strategy):
                continue
            if merge_duplicate_bar_signal(state, sig):
                continue
            state.setdefault("signals", []).append(asdict(sig))
            append_event(
                events_path,
                {
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "action": "candidate_signal",
                    "signal": asdict(sig),
                },
            )

    save_state(state_path, state)
    print(json.dumps(summarize(state), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
