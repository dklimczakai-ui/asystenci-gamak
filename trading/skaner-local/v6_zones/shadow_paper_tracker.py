"""Paper tracker dla systemu shadow Fable 5.

Modul nie sklada zlecen i nie uzywa prywatnych endpointow gieldy. Zamienia
unikalne rekordy ``signal`` z ``shadow_evaluator`` na wirtualne pozycje,
rozlicza je na zamknietych swiecach 5m i generuje raport skutecznosci.

Najwazniejsze zasady:

* jeden ``signal_key`` = jeden paper trade;
* intrabar SL+TP = SL (wariant konserwatywny);
* MFE i MAE sa liczone w jednostkach poczatkowego R;
* po 72 godzinach nierozstrzygnieta pozycja dostaje ``TIMEOUT_72H``;
* silnik A ma staly TP i break-even po +2R;
* silniki B/C sa runnerami z trailingiem po +2R;
* stan jest zapisywany atomowo, a resolution ma osobny rekord JSONL.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable


STATE_VERSION = 1
FIVE_MIN_MS = 5 * 60 * 1000
ONE_HOUR_MS = 60 * 60 * 1000
TIMEOUT_HOURS = 72
TRAIL_AFTER_R = 2.0
TRAIL_ATR_BUFFER = 0.25


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None = None) -> str:
    return (dt or _utc_now()).astimezone(timezone.utc).isoformat()


def _parse_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, (int, float)):
        # Timestampy OHLCV sa w milisekundach, Unix time bywa w sekundach.
        seconds = float(value) / 1000.0 if float(value) > 10_000_000_000 else float(value)
        dt = datetime.fromtimestamp(seconds, tz=timezone.utc)
    else:
        text = str(value or "").strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _ms(value: Any) -> int:
    return int(_parse_dt(value).timestamp() * 1000)


def _finite_float(value: Any, default: float | None = None) -> float | None:
    try:
        result = float(value)
        return result if math.isfinite(result) else default
    except (TypeError, ValueError):
        return default


def _empty_state() -> dict[str, Any]:
    now = _iso()
    return {
        "version": STATE_VERSION,
        "created_ts": now,
        "updated_ts": now,
        "bootstrap_complete": False,
        "duplicates_suppressed": 0,
        "trades": {},
    }


def load_state(path: Path) -> dict[str, Any]:
    try:
        if path.exists():
            state = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(state, dict):
                state.setdefault("version", STATE_VERSION)
                state.setdefault("bootstrap_complete", False)
                state.setdefault("duplicates_suppressed", 0)
                state.setdefault("trades", {})
                return state
    except (OSError, json.JSONDecodeError):
        pass
    return _empty_state()


def _save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    state["updated_ts"] = _iso()
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(
        json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    os.replace(temp, path)


def _signal_to_trade(record: dict[str, Any]) -> dict[str, Any]:
    key = str(record.get("signal_key") or "").strip()
    if not key:
        raise ValueError("signal_without_signal_key")

    raw = record.get("raw") if isinstance(record.get("raw"), dict) else {}
    entry = _finite_float(raw.get("px"))
    sl = _finite_float(raw.get("sl"))
    tp = _finite_float(raw.get("tp"))
    if entry is None or sl is None:
        raise ValueError(f"signal_without_entry_or_sl:{key}")
    risk = abs(entry - sl)
    if risk <= 0:
        raise ValueError(f"signal_with_zero_risk:{key}")

    side = str(record.get("side") or "").lower()
    if side not in {"long", "short"}:
        raise ValueError(f"signal_with_bad_side:{key}")

    signal_ts = _parse_dt(record.get("ts_utc") or _utc_now())
    strategy = str(record.get("strategy") or "UNKNOWN")
    cost_r = max(0.0, float(_finite_float(raw.get("cost_r"), 0.0) or 0.0))
    runner = strategy in {"TREND_RUNNER", "ENSEMBLE_BREAKOUT"} or tp is None

    return {
        "signal_key": key,
        "status": "open",
        "symbol": str(record.get("symbol") or ""),
        "strategy": strategy,
        "side": side,
        "signal_ts": signal_ts.isoformat(),
        "expires_ts": (signal_ts + timedelta(hours=TIMEOUT_HOURS)).isoformat(),
        "entry": entry,
        "sl_init": sl,
        "sl_current": sl,
        "stop_kind": "initial",
        "tp": tp,
        "risk": risk,
        "cost_r": cost_r,
        "runner": runner,
        "trail_armed": False,
        "mfe_r": 0.0,
        "mae_r": 0.0,
        "bars_processed": 0,
        "last_bar_ts_ms": None,
        "duplicate_count": 0,
        "last_seen_ts": signal_ts.isoformat(),
        "outcome": None,
        "r_result": None,
        "exit_price": None,
        "resolved_ts": None,
        "resolution_logged": False,
        "resolution": None,
        # Pelny snapshot warunkow jest potrzebny do analiz first_fail/crowding.
        "signal": record,
    }


def _register_in_state(
    state: dict[str, Any], record: dict[str, Any]
) -> tuple[bool, dict[str, Any]]:
    key = str(record.get("signal_key") or "").strip()
    trades = state.setdefault("trades", {})
    if key and key in trades:
        trade = trades[key]
        trade["duplicate_count"] = int(trade.get("duplicate_count", 0) or 0) + 1
        trade["last_seen_ts"] = str(record.get("ts_utc") or _iso())
        state["duplicates_suppressed"] = int(state.get("duplicates_suppressed", 0) or 0) + 1
        return False, trade

    trade = _signal_to_trade(record)
    trades[trade["signal_key"]] = trade
    return True, trade


def register_signal(path: Path, record: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    """Rejestruje sygnal albo tlumi duplikat tego samego ``signal_key``."""
    state = load_state(path)
    created, trade = _register_in_state(state, record)
    _save_state(path, state)
    return created, trade


def bootstrap_from_logs(log_dir: Path, state_path: Path) -> dict[str, int]:
    """Importuje historyczne sygnaly JSONL do stanu, jeden raz.

    Funkcja nie rozlicza pozycji. Jej zadaniem jest odzyskanie juz zebranych
    sygnalow i ustawienie deduplikacji przed pierwszym nowym cyklem.
    """
    state = load_state(state_path)
    if state.get("bootstrap_complete"):
        return {"created": 0, "duplicates": 0, "invalid": 0}

    created = duplicates = invalid = 0
    for path in sorted(log_dir.glob("shadow_*.jsonl")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                invalid += 1
                continue
            if record.get("type") != "signal":
                continue
            try:
                is_new, _ = _register_in_state(state, record)
                created += int(is_new)
                duplicates += int(not is_new)
            except (TypeError, ValueError):
                invalid += 1

    state["bootstrap_complete"] = True
    _save_state(state_path, state)
    return {"created": created, "duplicates": duplicates, "invalid": invalid}


def _normalise_bars(bars: Iterable[dict[str, Any]]) -> list[dict[str, float | int]]:
    out: dict[int, dict[str, float | int]] = {}
    for bar in bars:
        try:
            ts = int(bar["ts"])
            if ts < 10_000_000_000:
                ts *= 1000
            item: dict[str, float | int] = {
                "ts": ts,
                "open": float(bar["open"]),
                "high": float(bar["high"]),
                "low": float(bar["low"]),
                "close": float(bar["close"]),
                "volume": float(bar.get("volume", 0.0) or 0.0),
            }
            out[ts] = item
        except (KeyError, TypeError, ValueError):
            continue
    return [out[key] for key in sorted(out)]


def _atr14_at(hourly: list[dict[str, float | int]], bar_close_ms: int) -> tuple[float | None, list[dict[str, float | int]]]:
    closed = [bar for bar in hourly if int(bar["ts"]) + ONE_HOUR_MS <= bar_close_ms]
    if len(closed) < 15:
        return None, closed
    trs: list[float] = []
    for index in range(1, len(closed)):
        bar = closed[index]
        prev = closed[index - 1]
        high, low, prev_close = float(bar["high"]), float(bar["low"]), float(prev["close"])
        trs.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))
    return (sum(trs[-14:]) / 14 if len(trs) >= 14 else None), closed


def _gross_r(trade: dict[str, Any], price: float) -> float:
    if trade["side"] == "long":
        return (price - float(trade["entry"])) / float(trade["risk"])
    return (float(trade["entry"]) - price) / float(trade["risk"])


def _resolution_record(trade: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "resolution",
        "signal_key": trade["signal_key"],
        "symbol": trade["symbol"],
        "strategy": trade["strategy"],
        "side": trade["side"],
        "outcome": trade["outcome"],
        "r_result": trade["r_result"],
        "mfe_r": trade["mfe_r"],
        "mae_r": trade["mae_r"],
        "bars_to_resolution": trade["bars_processed"],
        "resolved_ts": trade["resolved_ts"],
        "entry": trade["entry"],
        "exit_price": trade["exit_price"],
        "sl_init": trade["sl_init"],
        "tp": trade.get("tp"),
        "cost_r": trade.get("cost_r", 0.0),
    }


def _close_trade(
    trade: dict[str, Any], outcome: str, exit_price: float, resolved_ts: str
) -> None:
    gross = _gross_r(trade, exit_price)
    net = gross - float(trade.get("cost_r", 0.0) or 0.0)
    trade.update(
        {
            "status": "closed",
            "outcome": outcome,
            "r_result": round(net, 4),
            "exit_price": round(float(exit_price), 12),
            "resolved_ts": resolved_ts,
            "resolution_logged": False,
        }
    )
    trade["resolution"] = _resolution_record(trade)


def _arm_management(
    trade: dict[str, Any], bar: dict[str, float | int], hourly: list[dict[str, float | int]]
) -> None:
    close = float(bar["close"])
    close_r = _gross_r(trade, close)
    if close_r < TRAIL_AFTER_R and not trade.get("trail_armed"):
        return

    entry = float(trade["entry"])
    current = float(trade["sl_current"])
    side = trade["side"]
    if not trade.get("runner"):
        # Break-even po kosztach: po trafieniu stopa wynik netto jest ~0R.
        offset = float(trade.get("cost_r", 0.0) or 0.0) * float(trade["risk"])
        be = entry + offset if side == "long" else entry - offset
        trade["sl_current"] = max(current, be) if side == "long" else min(current, be)
        trade["stop_kind"] = "breakeven"
        trade["trail_armed"] = True
        return

    trade["trail_armed"] = True
    bar_close_ms = int(bar["ts"]) + FIVE_MIN_MS
    atr, closed_h = _atr14_at(hourly, bar_close_ms)
    if atr is None or len(closed_h) < 3:
        candidate = entry
    elif side == "long":
        candidate = min(float(item["low"]) for item in closed_h[-3:]) - TRAIL_ATR_BUFFER * atr
    else:
        candidate = max(float(item["high"]) for item in closed_h[-3:]) + TRAIL_ATR_BUFFER * atr

    if side == "long":
        new_stop = max(current, entry, candidate)
        # Stop nie moze zostac ustawiony powyzej aktualnego close.
        trade["sl_current"] = min(new_stop, close)
    else:
        new_stop = min(current, entry, candidate)
        trade["sl_current"] = max(new_stop, close)
    trade["stop_kind"] = "trailing" if abs(float(trade["sl_current"]) - entry) > 1e-12 else "breakeven"


def _resolve_one(
    trade: dict[str, Any], bars_5m: list[dict[str, float | int]], bars_1h: list[dict[str, float | int]]
) -> None:
    signal_ms = _ms(trade["signal_ts"])
    first_full_bar = ((signal_ms + FIVE_MIN_MS - 1) // FIVE_MIN_MS) * FIVE_MIN_MS
    last_seen = int(trade.get("last_bar_ts_ms") or 0)
    expiry_ms = _ms(trade["expires_ts"])

    for bar in bars_5m:
        ts = int(bar["ts"])
        if ts < first_full_bar or ts <= last_seen:
            continue

        high, low, close = float(bar["high"]), float(bar["low"]), float(bar["close"])
        entry, risk = float(trade["entry"]), float(trade["risk"])
        current_sl = float(trade["sl_current"])
        tp = _finite_float(trade.get("tp"))

        if trade["side"] == "long":
            favorable = (high - entry) / risk
            adverse = (low - entry) / risk
            hit_sl = low <= current_sl
            hit_tp = tp is not None and high >= tp
        else:
            favorable = (entry - low) / risk
            adverse = (entry - high) / risk
            hit_sl = high >= current_sl
            hit_tp = tp is not None and low <= tp

        trade["mfe_r"] = round(max(float(trade.get("mfe_r", 0.0) or 0.0), favorable), 4)
        trade["mae_r"] = round(min(float(trade.get("mae_r", 0.0) or 0.0), adverse), 4)
        trade["bars_processed"] = int(trade.get("bars_processed", 0) or 0) + 1
        trade["last_bar_ts_ms"] = ts
        resolved_ts = datetime.fromtimestamp((ts + FIVE_MIN_MS) / 1000, tz=timezone.utc).isoformat()

        # Konserwatywnie: SL ma pierwszenstwo, takze gdy ten sam bar dotyka TP.
        if hit_sl:
            kind = str(trade.get("stop_kind") or "initial")
            if kind == "initial":
                outcome = "SL"
            elif kind == "breakeven":
                outcome = "BE"
            else:
                outcome = "TP" if _gross_r(trade, current_sl) > 0 else "BE"
            _close_trade(trade, outcome, current_sl, resolved_ts)
            return
        if hit_tp and tp is not None:
            _close_trade(trade, "TP", tp, resolved_ts)
            return

        _arm_management(trade, bar, bars_1h)

        if ts + FIVE_MIN_MS >= expiry_ms:
            _close_trade(trade, "TIMEOUT_72H", close, resolved_ts)
            return


def resolve_symbol(
    state_path: Path,
    symbol: str,
    bars_5m: Iterable[dict[str, Any]],
    bars_1h: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Aktualizuje wszystkie otwarte paper trady danego symbolu."""
    state = load_state(state_path)
    normal_5m = _normalise_bars(bars_5m)
    normal_1h = _normalise_bars(bars_1h)
    for trade in state.get("trades", {}).values():
        if trade.get("status") == "open" and trade.get("symbol") == symbol:
            _resolve_one(trade, normal_5m, normal_1h)
    _save_state(state_path, state)
    return pending_resolutions(state_path, symbol=symbol)


def pending_resolutions(state_path: Path, symbol: str | None = None) -> list[dict[str, Any]]:
    state = load_state(state_path)
    records: list[dict[str, Any]] = []
    for trade in state.get("trades", {}).values():
        if trade.get("status") != "closed" or trade.get("resolution_logged"):
            continue
        if symbol is not None and trade.get("symbol") != symbol:
            continue
        record = trade.get("resolution") or _resolution_record(trade)
        records.append(record)
    return records


def mark_resolutions_logged(state_path: Path, signal_keys: Iterable[str]) -> None:
    keys = set(signal_keys)
    if not keys:
        return
    state = load_state(state_path)
    for key in keys:
        trade = state.get("trades", {}).get(key)
        if trade and trade.get("status") == "closed":
            trade["resolution_logged"] = True
    _save_state(state_path, state)


def _metrics(trades: list[dict[str, Any]]) -> dict[str, Any]:
    closed = sorted(
        (trade for trade in trades if trade.get("status") == "closed"),
        key=lambda item: str(item.get("resolved_ts") or ""),
    )
    results = [float(trade.get("r_result") or 0.0) for trade in closed]
    equity = peak = max_dd = 0.0
    for result in results:
        equity += result
        peak = max(peak, equity)
        max_dd = min(max_dd, equity - peak)
    wins = sum(result > 0 for result in results)
    losses = sum(result < 0 for result in results)
    neutral = len(results) - wins - losses
    return {
        "total": len(trades),
        "open": sum(trade.get("status") == "open" for trade in trades),
        "closed": len(closed),
        "wins": wins,
        "losses": losses,
        "neutral": neutral,
        "win_rate_pct": round(100 * wins / len(closed), 2) if closed else None,
        "net_r": round(sum(results), 4),
        "avg_r": round(statistics.fmean(results), 4) if results else None,
        "median_mfe_r": round(statistics.median(float(t.get("mfe_r") or 0.0) for t in closed), 4) if closed else None,
        "median_mae_r": round(statistics.median(float(t.get("mae_r") or 0.0) for t in closed), 4) if closed else None,
        "max_drawdown_r": round(max_dd, 4),
        "outcomes": dict(sorted(defaultdict(int, {
            name: sum(trade.get("outcome") == name for trade in closed)
            for name in ("TP", "SL", "BE", "TIMEOUT_72H")
        }).items())),
    }


def build_report(state_path: Path) -> dict[str, Any]:
    state = load_state(state_path)
    trades = list(state.get("trades", {}).values())
    by_strategy: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_symbol: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for trade in trades:
        by_strategy[str(trade.get("strategy"))].append(trade)
        by_symbol[str(trade.get("symbol"))].append(trade)
    return {
        "generated_ts": _iso(),
        "mode": "paper_only_no_orders",
        "duplicates_suppressed": int(state.get("duplicates_suppressed", 0) or 0),
        "overall": _metrics(trades),
        "by_strategy": {name: _metrics(items) for name, items in sorted(by_strategy.items())},
        "by_symbol": {name: _metrics(items) for name, items in sorted(by_symbol.items())},
        "open_trades": [
            {
                "signal_key": trade["signal_key"],
                "symbol": trade["symbol"],
                "strategy": trade["strategy"],
                "side": trade["side"],
                "entry": trade["entry"],
                "sl_current": trade["sl_current"],
                "tp": trade.get("tp"),
                "mfe_r": trade.get("mfe_r"),
                "mae_r": trade.get("mae_r"),
                "expires_ts": trade["expires_ts"],
            }
            for trade in trades
            if trade.get("status") == "open"
        ],
    }


def write_report(state_path: Path, report_json: Path, report_md: Path) -> dict[str, Any]:
    report = build_report(state_path)
    report_json.parent.mkdir(parents=True, exist_ok=True)
    temp_json = report_json.with_suffix(report_json.suffix + ".tmp")
    temp_json.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(temp_json, report_json)

    overall = report["overall"]
    lines = [
        "# Raport paper trading — Shadow Fable 5",
        "",
        f"**Wygenerowano:** {report['generated_ts']}",
        "**Tryb:** wyłącznie paper, bez składania zleceń.",
        "",
        "## Wynik ogólny",
        "",
        f"- Unikalne sygnały: {overall['total']}",
        f"- Zamknięte: {overall['closed']}",
        f"- Otwarte: {overall['open']}",
        f"- Wynik: {overall['net_r']}R",
        f"- Średnia: {overall['avg_r']}R/trade",
        f"- Win rate: {overall['win_rate_pct']}%",
        f"- Maksymalne obsunięcie: {overall['max_drawdown_r']}R",
        f"- Stłumione duplikaty: {report['duplicates_suppressed']}",
        "",
        "## Strategie",
        "",
    ]
    for name, metrics in report["by_strategy"].items():
        lines.append(
            f"- **{name}:** {metrics['closed']}/{metrics['total']} zamkniętych, "
            f"wynik {metrics['net_r']}R, średnia {metrics['avg_r']}R"
        )
    lines.extend(["", "## Ważne", "", "n<30 oznacza wyłącznie test poprawności działania, nie dowód przewagi.", ""])
    temp_md = report_md.with_suffix(report_md.suffix + ".tmp")
    temp_md.write_text("\n".join(lines), encoding="utf-8")
    os.replace(temp_md, report_md)
    return report


def _append_resolution(log_dir: Path, record: dict[str, Any]) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    payload = dict(record)
    payload.setdefault("ts_utc", _iso())
    day = _utc_now().strftime("%Y%m%d")
    with (log_dir / f"shadow_{day}.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")


def _timeframe_ms(timeframe: str) -> int:
    return {"5m": FIVE_MIN_MS, "1h": ONE_HOUR_MS}[timeframe]


def fetch_ohlcv_range(ex: Any, symbol: str, timeframe: str, since_ms: int, until_ms: int | None = None) -> list[dict[str, Any]]:
    """Pobiera publiczne, zamkniete swiece z paginacja. Brak auth i zlecen."""
    interval = _timeframe_ms(timeframe)
    until = int(until_ms or _utc_now().timestamp() * 1000)
    cursor = max(0, int(since_ms))
    pair = f"{symbol}/USDT:USDT"
    rows: dict[int, dict[str, Any]] = {}
    for _ in range(50):
        batch = ex.fetch_ohlcv(pair, timeframe=timeframe, since=cursor, limit=1000) or []
        if not batch:
            break
        newest = cursor
        for item in batch:
            ts = int(item[0])
            newest = max(newest, ts)
            if ts + interval <= until:
                rows[ts] = {
                    "ts": ts,
                    "open": item[1], "high": item[2], "low": item[3],
                    "close": item[4], "volume": item[5],
                }
        next_cursor = newest + interval
        if next_cursor <= cursor or newest + interval >= until:
            break
        cursor = next_cursor
        rate_ms = int(getattr(ex, "rateLimit", 0) or 0)
        if rate_ms:
            time.sleep(rate_ms / 1000)
    return [rows[key] for key in sorted(rows)]


def backfill(log_dir: Path, state_path: Path) -> dict[str, Any]:
    """Importuje logi i rozlicza historyczne sygnaly na publicznych swiecach Gate."""
    bootstrap = bootstrap_from_logs(log_dir, state_path)
    state = load_state(state_path)
    open_by_symbol: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for trade in state.get("trades", {}).values():
        if trade.get("status") == "open":
            open_by_symbol[str(trade.get("symbol"))].append(trade)

    if open_by_symbol:
        import ccxt

        ex = ccxt.gateio({"options": {"defaultType": "swap"}, "enableRateLimit": True})
        now_ms = int(_utc_now().timestamp() * 1000)
        for symbol, trades in sorted(open_by_symbol.items()):
            oldest = min(_ms(trade["signal_ts"]) for trade in trades)
            bars_5m = fetch_ohlcv_range(ex, symbol, "5m", oldest - FIVE_MIN_MS, now_ms)
            bars_1h = fetch_ohlcv_range(ex, symbol, "1h", oldest - 24 * ONE_HOUR_MS, now_ms)
            resolutions = resolve_symbol(state_path, symbol, bars_5m, bars_1h)
            logged: list[str] = []
            for record in resolutions:
                _append_resolution(log_dir, record)
                logged.append(str(record["signal_key"]))
            mark_resolutions_logged(state_path, logged)

    report = write_report(
        state_path,
        log_dir / "paper_report.json",
        log_dir / "paper_report.md",
    )
    return {"bootstrap": bootstrap, "report": report}


def main() -> None:
    parser = argparse.ArgumentParser(description="Paper tracker systemu Shadow Fable 5")
    parser.add_argument("--backfill", action="store_true", help="Importuj logi i rozlicz historię")
    parser.add_argument("--log-dir", default=os.getenv("SHADOW_STATE_DIR", "/opt/scanner/state/shadow"))
    parser.add_argument("--state", default=os.getenv("SHADOW_PAPER_STATE_PATH"))
    args = parser.parse_args()

    log_dir = Path(args.log_dir)
    state_path = Path(args.state) if args.state else log_dir / "paper_state.json"
    if args.backfill:
        result = backfill(log_dir, state_path)
    else:
        bootstrap = bootstrap_from_logs(log_dir, state_path)
        report = write_report(state_path, log_dir / "paper_report.json", log_dir / "paper_report.md")
        result = {"bootstrap": bootstrap, "report": report}
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
