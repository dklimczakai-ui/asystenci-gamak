from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from v6_zones.shadow_paper_tracker import (
    bootstrap_from_logs,
    build_report,
    load_state,
    mark_resolutions_logged,
    register_signal,
    resolve_symbol,
)


BASE = datetime(2026, 7, 1, tzinfo=timezone.utc)


def ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)


def signal(
    key: str = "SOL|SWEEP_RECLAIM|PDL|1",
    strategy: str = "SWEEP_RECLAIM",
    side: str = "long",
    entry: float = 100.0,
    sl: float = 90.0,
    tp: float | None = 130.0,
    cost_r: float = 0.1,
) -> dict:
    return {
        "type": "signal",
        "ts_utc": (BASE + timedelta(seconds=1)).isoformat(),
        "symbol": "SOL",
        "strategy": strategy,
        "side": side,
        "signal_key": key,
        "conditions": {"PASS": True},
        "first_fail": None,
        "raw": {"px": entry, "sl": sl, "tp": tp, "cost_r": cost_r},
    }


def bar(offset_min: int, high: float, low: float, close: float, open_: float = 100.0) -> dict:
    return {
        "ts": ms(BASE + timedelta(minutes=offset_min)),
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": 1.0,
    }


def hourly_history() -> list[dict]:
    rows = []
    for index in range(24, 0, -1):
        rows.append(
            {
                "ts": ms(BASE - timedelta(hours=index)),
                "open": 110.0,
                "high": 111.0,
                "low": 109.0,
                "close": 110.0,
                "volume": 1.0,
            }
        )
    return rows


class ShadowPaperTrackerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.state_path = self.root / "paper_state.json"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_signal_key_is_deduplicated(self) -> None:
        created_1, _ = register_signal(self.state_path, signal())
        created_2, _ = register_signal(self.state_path, signal())
        state = load_state(self.state_path)
        self.assertTrue(created_1)
        self.assertFalse(created_2)
        self.assertEqual(1, len(state["trades"]))
        self.assertEqual(1, state["duplicates_suppressed"])

    def test_fixed_target_resolves_tp_and_tracks_excursions(self) -> None:
        register_signal(self.state_path, signal())
        updates = resolve_symbol(
            self.state_path,
            "SOL",
            [bar(5, 110, 95, 108), bar(10, 131, 105, 130)],
            hourly_history(),
        )
        self.assertEqual(1, len(updates))
        self.assertEqual("TP", updates[0]["outcome"])
        self.assertEqual(2.9, updates[0]["r_result"])
        self.assertEqual(3.1, updates[0]["mfe_r"])
        self.assertEqual(-0.5, updates[0]["mae_r"])

    def test_same_bar_tp_and_sl_is_conservative_sl(self) -> None:
        register_signal(self.state_path, signal())
        updates = resolve_symbol(
            self.state_path,
            "SOL",
            [bar(5, 131, 89, 110)],
            hourly_history(),
        )
        self.assertEqual("SL", updates[0]["outcome"])
        self.assertEqual(-1.1, updates[0]["r_result"])

    def test_short_fixed_target_is_resolved_symmetrically(self) -> None:
        register_signal(
            self.state_path,
            signal(
                key="SOL|SWEEP_RECLAIM|PDH|2",
                side="short",
                entry=100.0,
                sl=110.0,
                tp=70.0,
            ),
        )
        updates = resolve_symbol(
            self.state_path,
            "SOL",
            [bar(5, 105, 69, 71)],
            hourly_history(),
        )
        self.assertEqual("TP", updates[0]["outcome"])
        self.assertEqual(2.9, updates[0]["r_result"])
        self.assertEqual(3.1, updates[0]["mfe_r"])
        self.assertEqual(-0.5, updates[0]["mae_r"])

    def test_fixed_target_moves_to_cost_adjusted_break_even_after_2r(self) -> None:
        register_signal(self.state_path, signal(tp=140.0))
        updates = resolve_symbol(
            self.state_path,
            "SOL",
            [bar(5, 121, 99, 121), bar(10, 105, 100.5, 102)],
            hourly_history(),
        )
        self.assertEqual("BE", updates[0]["outcome"])
        self.assertEqual(0.0, updates[0]["r_result"])

    def test_runner_trails_after_2r(self) -> None:
        register_signal(
            self.state_path,
            signal(
                strategy="ENSEMBLE_BREAKOUT",
                key="SOL|BREAKOUT|long|1",
                tp=None,
            ),
        )
        updates = resolve_symbol(
            self.state_path,
            "SOL",
            [bar(5, 125, 99, 121), bar(10, 111, 108, 109)],
            hourly_history(),
        )
        self.assertEqual("TP", updates[0]["outcome"])
        self.assertGreater(updates[0]["r_result"], 0)

    def test_unresolved_runner_times_out_after_72_hours(self) -> None:
        register_signal(
            self.state_path,
            signal(
                strategy="TREND_RUNNER",
                key="SOL|TREND_RUNNER|long|1",
                tp=None,
            ),
        )
        bars = [bar(i, 105, 95, 102) for i in range(5, 72 * 60 + 10, 5)]
        updates = resolve_symbol(self.state_path, "SOL", bars, hourly_history())
        self.assertEqual("TIMEOUT_72H", updates[0]["outcome"])
        self.assertEqual(0.1, updates[0]["r_result"])

    def test_bootstrap_imports_unique_historical_signals(self) -> None:
        log = self.root / "shadow_20260701.jsonl"
        first = signal()
        second = signal(key="SOL|BREAKOUT|short|2", strategy="ENSEMBLE_BREAKOUT", side="short", sl=110, tp=None)
        log.write_text(
            "\n".join(json.dumps(item) for item in (first, first, second)) + "\n",
            encoding="utf-8",
        )
        result = bootstrap_from_logs(self.root, self.state_path)
        self.assertEqual({"created": 2, "duplicates": 1, "invalid": 0}, result)
        self.assertEqual(2, len(load_state(self.state_path)["trades"]))

    def test_resolution_ack_and_report(self) -> None:
        register_signal(self.state_path, signal())
        updates = resolve_symbol(
            self.state_path,
            "SOL",
            [bar(5, 131, 95, 130)],
            hourly_history(),
        )
        mark_resolutions_logged(self.state_path, [updates[0]["signal_key"]])
        report = build_report(self.state_path)
        self.assertEqual(1, report["overall"]["closed"])
        self.assertEqual(1, report["overall"]["wins"])
        self.assertEqual(2.9, report["overall"]["net_r"])


if __name__ == "__main__":
    unittest.main()
