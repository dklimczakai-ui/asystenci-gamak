"""Trade idea tracker.

Paper trading must model one idea as one idea. If the same symbol, direction
and zone fires repeatedly before resolution, the later events are updates, not
fresh trades.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def _now_ts() -> float:
    return datetime.now(timezone.utc).timestamp()


def _zone_key(symbol: str, direction: str, zone_center: float) -> str:
    return f"{symbol}|{direction}|{round(zone_center, 4)}"


def load_trade_idea_state(path: Path) -> dict:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"ideas": {}}


def save_trade_idea_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def register_trade_idea(
    path: Path,
    symbol: str,
    direction: str,
    zone_center: float,
    ttl_hours: float = 12.0,
) -> tuple[bool, str]:
    state = load_trade_idea_state(path)
    ideas = state.setdefault("ideas", {})
    key = _zone_key(symbol, direction, zone_center)
    now = _now_ts()
    ttl = ttl_hours * 3600

    # Drop stale ideas opportunistically.
    for old_key in list(ideas.keys()):
        created = float(ideas[old_key].get("created_ts", 0) or 0)
        if now - created > ttl:
            ideas.pop(old_key, None)

    if key in ideas:
        ideas[key]["last_seen_ts"] = now
        ideas[key]["updates"] = int(ideas[key].get("updates", 0)) + 1
        save_trade_idea_state(path, state)
        return False, key

    ideas[key] = {
        "symbol": symbol,
        "direction": direction,
        "zone_center": zone_center,
        "created_ts": now,
        "last_seen_ts": now,
        "updates": 0,
    }
    save_trade_idea_state(path, state)
    return True, key
