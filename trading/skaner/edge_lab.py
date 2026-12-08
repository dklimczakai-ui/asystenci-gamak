"""Verified Edge Lab.

Local audit analyzer for paper/live signal streams. It answers one question:
which setups have evidence of edge, and which ones should stay blocked?
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable


@dataclass
class Signal:
    signal_id: str
    ts: str
    version: str
    symbol: str
    direction: str
    playbook: str
    entry: float | None
    sl: float | None
    tp: float | None
    rr: float | None
    score: float | None
    n_tools: int | None
    sources: str
    mode: str
    market_regime: str
    value_migration: str
    price_location: str
    trend_1d: str
    trend_1h: str
    idea_key: str
    outcome: str = "OPEN"
    pnl_r: float | None = None
    mfe_r: float | None = None
    mae_r: float | None = None
    closed_ts: str | None = None


def _read_jsonl(paths: Iterable[Path]) -> Iterable[dict[str, Any]]:
    for path in paths:
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8") as handle:
            for line_no, line in enumerate(handle, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Bad JSON in {path}:{line_no}: {exc}") from exc


def _as_float(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_int(value: Any) -> int | None:
    try:
        if value is None or value == "":
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _hour_bucket(ts: str) -> str:
    try:
        return f"{datetime.fromisoformat(ts.replace('Z', '+00:00')).hour:02d}:00"
    except ValueError:
        return "unknown"


def _pnl_from_outcome(outcome: str, rr: float | None) -> float | None:
    if outcome == "TP":
        return rr if rr is not None else 1.0
    if outcome in {"SL", "SL_FIRST_CONSERVATIVE"}:
        return -1.0
    return None


def load_v62(paths: list[Path]) -> list[Signal]:
    signals: dict[str, Signal] = {}
    pending_outcomes: dict[str, dict[str, Any]] = {}

    for row in _read_jsonl(paths):
        action = row.get("action")
        if action == "paper_signal":
            auction = row.get("auction_context") or {}
            bias = row.get("market_bias") or {}
            signal_id = str(row.get("paper_signal_id") or row.get("signal_id") or "")
            if not signal_id:
                continue
            sig = Signal(
                signal_id=signal_id,
                ts=str(row.get("ts") or ""),
                version="V6.2",
                symbol=str(row.get("symbol") or ""),
                direction=str(row.get("direction") or ""),
                playbook=str(row.get("playbook") or "UNKNOWN"),
                entry=_as_float(row.get("entry_planned")),
                sl=_as_float(row.get("sl")),
                tp=_as_float(row.get("tp")),
                rr=_as_float(row.get("rr")),
                score=_as_float(row.get("score")),
                n_tools=_as_int(row.get("n_tools")),
                sources=str(row.get("sources") or ""),
                mode=str(row.get("mode") or ""),
                market_regime=str(bias.get("regime") or auction.get("regime") or ""),
                value_migration=str(auction.get("value_migration") or ""),
                price_location=str(auction.get("price_location") or bias.get("location") or ""),
                trend_1d=str(bias.get("trend_1d") or ""),
                trend_1h=str(bias.get("trend_1h") or ""),
                idea_key=str(row.get("idea_key") or ""),
            )
            signals[signal_id] = sig
            if signal_id in pending_outcomes:
                _apply_outcome(sig, pending_outcomes[signal_id])
        elif action == "paper_outcome":
            signal_id = str(row.get("signal_id") or "")
            if not signal_id:
                continue
            if signal_id in signals:
                _apply_outcome(signals[signal_id], row)
            else:
                pending_outcomes[signal_id] = row

    return list(signals.values())


def load_v5_attempts(paths: list[Path]) -> list[Signal]:
    out: list[Signal] = []
    for row in _read_jsonl(paths):
        ts = str(row.get("timestamp") or row.get("audit_ts") or "")
        symbol = str(row.get("symbol") or "").replace("/USDT:USDT", "")
        direction = str(row.get("direction") or "")
        signal_id = f"V5.2|{symbol}|{direction}|{ts}"
        out.append(
            Signal(
                signal_id=signal_id,
                ts=ts,
                version="V5.2",
                symbol=symbol,
                direction=direction,
                playbook="V5_PULLBACK_EMA20_GUARD_TUNE",
                entry=_as_float(row.get("entry_price")),
                sl=_as_float(row.get("sl_price")),
                tp=_as_float(row.get("tp1_price")),
                rr=None,
                score=None,
                n_tools=None,
                sources="gate_audit",
                mode="gate_attempt",
                market_regime="",
                value_migration="",
                price_location="",
                trend_1d="",
                trend_1h="",
                idea_key=signal_id,
                outcome="BLOCKED_GATE_IP" if not row.get("success") else "EXECUTED",
                pnl_r=None,
            )
        )
    return out


def _apply_outcome(sig: Signal, row: dict[str, Any]) -> None:
    sig.outcome = str(row.get("outcome") or "OPEN")
    sig.rr = _as_float(row.get("rr")) or sig.rr
    sig.pnl_r = _pnl_from_outcome(sig.outcome, sig.rr)
    sig.mfe_r = _as_float(row.get("mfe_r"))
    sig.mae_r = _as_float(row.get("mae_r"))
    sig.closed_ts = str(row.get("closed_ts") or "") or None


def summarize(signals: list[Signal], key: str) -> list[dict[str, Any]]:
    groups: dict[tuple[str, ...], list[Signal]] = defaultdict(list)
    for sig in signals:
        parts = []
        for item in key.split(","):
            item = item.strip()
            if item == "hour":
                parts.append(_hour_bucket(sig.ts))
            else:
                parts.append(str(getattr(sig, item)))
        groups[tuple(parts)].append(sig)

    rows: list[dict[str, Any]] = []
    for group_key, items in groups.items():
        closed = [s for s in items if s.pnl_r is not None]
        pnl = sum(s.pnl_r or 0 for s in closed)
        wins = sum(1 for s in closed if (s.pnl_r or 0) > 0)
        losses = sum(1 for s in closed if (s.pnl_r or 0) < 0)
        rows.append(
            {
                "group": " | ".join(group_key),
                "signals": len(items),
                "closed": len(closed),
                "wins": wins,
                "losses": losses,
                "win_rate": round(wins / len(closed) * 100, 2) if closed else None,
                "net_r": round(pnl, 4),
                "avg_r": round(pnl / len(closed), 4) if closed else None,
                "avg_mfe_r": _avg([s.mfe_r for s in closed]),
                "avg_mae_r": _avg([s.mae_r for s in closed]),
            }
        )
    return sorted(rows, key=lambda r: (r["net_r"], r["closed"]), reverse=True)


def _avg(values: Iterable[float | None]) -> float | None:
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return round(sum(clean) / len(clean), 4)


def write_signals_csv(path: Path, signals: list[Signal]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(Signal.__dataclass_fields__.keys())
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for sig in signals:
            writer.writerow({field: getattr(sig, field) for field in fields})


def write_summary_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "group",
        "signals",
        "closed",
        "wins",
        "losses",
        "win_rate",
        "net_r",
        "avg_r",
        "avg_mfe_r",
        "avg_mae_r",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze trading audit files for verified edge.")
    parser.add_argument("--v62", nargs="*", default=[], help="V6.2 WEEX JSONL audit files")
    parser.add_argument("--v5", nargs="*", default=[], help="V5.2 Gate JSONL audit files")
    parser.add_argument("--out-dir", default="materialy/raporty/edge_lab", help="Output directory")
    parser.add_argument("--group-by", default="version,playbook", help="Comma-separated Signal fields; use hour for hour bucket")
    args = parser.parse_args()

    signals: list[Signal] = []
    signals.extend(load_v62([Path(p) for p in args.v62]))
    signals.extend(load_v5_attempts([Path(p) for p in args.v5]))

    out_dir = Path(args.out_dir)
    write_signals_csv(out_dir / "signals.csv", signals)
    summary = summarize(signals, args.group_by)
    write_summary_csv(out_dir / f"summary_by_{args.group_by.replace(',', '_')}.csv", summary)

    closed = [s for s in signals if s.pnl_r is not None]
    net_r = sum(s.pnl_r or 0 for s in closed)
    print(f"signals={len(signals)} closed={len(closed)} net_r={net_r:.4f}")
    for row in summary[:20]:
        print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
