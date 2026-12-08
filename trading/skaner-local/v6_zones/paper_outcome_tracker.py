"""Paper outcome tracker for V6.2.

Stores paper signals locally and marks TP/SL outcomes on later bars. This gives
the audit stream a real feedback loop without placing orders.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


def _load(path: Path) -> dict:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"signals": []}


def _save(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def record_paper_signal(path: Path, record: dict) -> str:
    state = _load(path)
    signal_id = f"{record['symbol']}|{record['direction']}|{record['ts']}|{round(float(record['entry_planned']), 6)}"
    state.setdefault("signals", []).append({
        "id": signal_id,
        "status": "open",
        "ts": record["ts"],
        "symbol": record["symbol"],
        "direction": record["direction"],
        "entry": float(record["entry_planned"]),
        "sl": float(record["sl"]),
        "tp": float(record["tp"]),
        "rr": float(record["rr"]),
        "playbook": record.get("playbook"),
        "idea_key": record.get("idea_key"),
        "mfe_r": 0.0,
        "mae_r": 0.0,
        "closed_ts": None,
        "outcome": None,
    })
    _save(path, state)
    return signal_id


def update_paper_outcomes(path: Path, symbol: str, bars: pd.DataFrame) -> list[dict]:
    state = _load(path)
    signals = state.setdefault("signals", [])
    updates: list[dict] = []
    if len(bars) == 0:
        return updates

    bars = bars.copy()
    bars["ts"] = pd.to_datetime(bars["ts"], utc=True)

    for sig in signals:
        if sig.get("status") != "open" or sig.get("symbol") != symbol:
            continue

        try:
            start_ts = pd.Timestamp(sig["ts"])
            if start_ts.tzinfo is None:
                start_ts = start_ts.tz_localize("UTC")
            after = bars[bars["ts"] > start_ts]
            if len(after) == 0:
                continue

            direction = sig["direction"]
            entry = float(sig["entry"])
            sl = float(sig["sl"])
            tp = float(sig["tp"])
            risk = abs(entry - sl)
            if risk <= 0:
                continue

            best_mfe = float(sig.get("mfe_r", 0.0) or 0.0)
            worst_mae = float(sig.get("mae_r", 0.0) or 0.0)
            outcome = None
            closed_ts = None

            for _, bar in after.iterrows():
                high = float(bar["high"])
                low = float(bar["low"])
                if direction == "LONG":
                    best_mfe = max(best_mfe, (high - entry) / risk)
                    worst_mae = min(worst_mae, (low - entry) / risk)
                    hit_sl = low <= sl
                    hit_tp = high >= tp
                else:
                    best_mfe = max(best_mfe, (entry - low) / risk)
                    worst_mae = min(worst_mae, (entry - high) / risk)
                    hit_sl = high >= sl
                    hit_tp = low <= tp

                if hit_sl and hit_tp:
                    outcome = "SL_FIRST_CONSERVATIVE"
                    closed_ts = bar["ts"].isoformat()
                    break
                if hit_sl:
                    outcome = "SL"
                    closed_ts = bar["ts"].isoformat()
                    break
                if hit_tp:
                    outcome = "TP"
                    closed_ts = bar["ts"].isoformat()
                    break

            sig["mfe_r"] = round(best_mfe, 4)
            sig["mae_r"] = round(worst_mae, 4)
            if outcome:
                sig["status"] = "closed"
                sig["outcome"] = outcome
                sig["closed_ts"] = closed_ts
                sig["updated_ts"] = datetime.now(timezone.utc).isoformat()
                updates.append({
                    "signal_id": sig["id"],
                    "symbol": symbol,
                    "direction": direction,
                    "action": "paper_outcome",
                    "outcome": outcome,
                    "closed_ts": closed_ts,
                    "rr": sig["rr"],
                    "playbook": sig.get("playbook"),
                    "idea_key": sig.get("idea_key"),
                    "mfe_r": sig["mfe_r"],
                    "mae_r": sig["mae_r"],
                })
        except Exception as exc:
            updates.append({
                "symbol": symbol,
                "action": "paper_outcome_error",
                "error": str(exc),
                "signal_id": sig.get("id"),
            })

    _save(path, state)
    return updates
