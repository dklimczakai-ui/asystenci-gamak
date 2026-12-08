"""Testy mostka real dla Shadow Fable 5 (real_trader_shadow)."""
from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from v6_zones import real_trader_shadow as bridge


def _paper_trade(key="SOL|BREAKOUT|long|1", age_min=2.0, **kw):
    ts = datetime.now(timezone.utc) - timedelta(minutes=age_min)
    base = dict(
        signal_key=key, status="open", symbol="SOL", strategy="ENSEMBLE_BREAKOUT",
        side="long", signal_ts=ts.isoformat(), entry=100.0, sl_init=98.0,
        sl_current=98.0, stop_kind="initial", tp=None, risk=2.0, runner=True,
    )
    base.update(kw)
    return {key: base}


def _mock_executor(px=100.05):
    ex = MagicMock()
    ex.api_key = "x"
    ex.ex.fetch_ticker.return_value = {"last": px}
    ex.guards_ok.return_value = (True, "ok")
    result = SimpleNamespace(
        success=True, entry_price=px, contracts=1.5, notional=150.0,
        entry_order_id="e1", sl_order_id="s1", tp_order_id="", error="",
    )
    ex.place_long.return_value = result
    ex.place_short.return_value = result
    return ex


class OpenNewLegsTests(unittest.TestCase):
    def test_executes_fresh_signal_without_tp(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        with patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, _paper_trade())
        exd.place_long.assert_called_once()
        _, kwargs = exd.place_long.call_args
        self.assertFalse(kwargs["attach_tp1"])
        self.assertFalse(kwargs["record_leg"])
        self.assertEqual(kwargs["client_prefix"], "t-shdw-")
        self.assertEqual(len(state["legs"]), 1)
        leg = list(state["legs"].values())[0]
        self.assertEqual(leg["status"], "open")
        self.assertIsNone(leg["tp"])

    def test_skips_stale_signal(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        with patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, _paper_trade(age_min=30))
        exd.place_long.assert_not_called()
        self.assertEqual(list(state["decisions"].values())[0]["decision"], "skipped_stale")

    def test_skips_on_price_drift(self) -> None:
        exd = _mock_executor(px=101.0)  # 1% drift > 0.3%
        state = {"legs": {}, "decisions": {}}
        with patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, _paper_trade())
        exd.place_long.assert_not_called()
        self.assertEqual(list(state["decisions"].values())[0]["decision"], "skipped_px_drift")

    def test_guard_block_leaves_signal_for_retry(self) -> None:
        exd = _mock_executor()
        exd.guards_ok.return_value = (False, "total_open_cap: 3 >= 3")
        state = {"legs": {}, "decisions": {}}
        with patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, _paper_trade())
        exd.place_long.assert_not_called()
        self.assertEqual(state["decisions"], {})  # brak decyzji = retry w nastepnym cyklu


class BlockEnginesTests(unittest.TestCase):
    """Czarna lista silnikow (SHADOW_REAL_BLOCK_ENGINES) — od 2026-08-03."""

    def test_blocked_engine_does_not_enter(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        paper = _paper_trade(strategy="TREND_RUNNER")
        with patch.object(bridge, "BLOCK_ENGINES", {"TREND_RUNNER"}), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, paper)
        exd.place_long.assert_not_called()
        self.assertEqual(state["legs"], {})
        dec = list(state["decisions"].values())[0]
        self.assertEqual(dec["decision"], "skipped_engine_blocked")
        self.assertEqual(dec["strategy"], "TREND_RUNNER")

    def test_allowed_engine_still_enters(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        paper = _paper_trade(strategy="ENSEMBLE_BREAKOUT")
        with patch.object(bridge, "BLOCK_ENGINES", {"TREND_RUNNER"}), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, paper)
        exd.place_long.assert_called_once()
        self.assertEqual(len(state["legs"]), 1)

    def test_empty_blocklist_blocks_nothing(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        paper = _paper_trade(strategy="TREND_RUNNER")
        with patch.object(bridge, "BLOCK_ENGINES", set()), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, paper)
        exd.place_long.assert_called_once()

    def test_filters_on_strategy_field_not_signal_key(self) -> None:
        """Pulapka nazewnicza: signal_key mowi BREAKOUT, a strategy TREND_RUNNER.

        Filtr MUSI isc po polu `strategy`. Gdyby szedl po signal_key, ten trade
        wszedlby na real mimo blokady.
        """
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        paper = _paper_trade(key="AVAX|BREAKOUT|short|1", strategy="TREND_RUNNER")
        with patch.object(bridge, "BLOCK_ENGINES", {"TREND_RUNNER"}), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, paper)
        exd.place_long.assert_not_called()
        self.assertEqual(
            list(state["decisions"].values())[0]["decision"], "skipped_engine_blocked")

    def test_blocklist_is_case_insensitive(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        paper = _paper_trade(strategy="trend_runner")
        with patch.object(bridge, "BLOCK_ENGINES", {"TREND_RUNNER"}), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, paper)
        exd.place_long.assert_not_called()


class AllowSymbolsTests(unittest.TestCase):
    """Bariera ekspozycji (SHADOW_REAL_SYMBOLS) — od 2026-08-03.

    Mostek jest lustrem paper trackera: poszerzenie uniwersum w evaluatorze
    poszerzyloby real. Ta allowlista rozspaja paper od realu.
    """

    def test_symbol_outside_allowlist_blocked(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        paper = _paper_trade(symbol="DOGE")
        with patch.object(bridge, "ALLOW_SYMBOLS", {"SOL", "AVAX"}), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, paper)
        exd.place_long.assert_not_called()
        self.assertEqual(state["legs"], {})
        dec = list(state["decisions"].values())[0]
        self.assertEqual(dec["decision"], "skipped_symbol_not_allowed")
        self.assertEqual(dec["symbol"], "DOGE")

    def test_symbol_inside_allowlist_enters(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        with patch.object(bridge, "ALLOW_SYMBOLS", {"SOL", "AVAX"}), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, _paper_trade(symbol="SOL"))
        exd.place_long.assert_called_once()

    def test_empty_allowlist_allows_everything(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        with patch.object(bridge, "ALLOW_SYMBOLS", set()), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, _paper_trade(symbol="DOGE"))
        exd.place_long.assert_called_once()

    def test_allowlist_is_case_insensitive(self) -> None:
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        with patch.object(bridge, "ALLOW_SYMBOLS", {"SOL"}), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, _paper_trade(symbol="sol"))
        exd.place_long.assert_called_once()

    def test_symbol_barrier_runs_before_engine_filter(self) -> None:
        """Symbol spoza listy odpada na symbolu, nie na silniku — czytelny audyt."""
        exd = _mock_executor()
        state = {"legs": {}, "decisions": {}}
        paper = _paper_trade(symbol="DOGE", strategy="TREND_RUNNER")
        with patch.object(bridge, "ALLOW_SYMBOLS", {"SOL"}), \
             patch.object(bridge, "BLOCK_ENGINES", {"TREND_RUNNER"}), \
             patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.open_new_legs(exd, state, paper)
        exd.place_long.assert_not_called()
        self.assertEqual(
            list(state["decisions"].values())[0]["decision"], "skipped_symbol_not_allowed")


class ManageLegsTests(unittest.TestCase):
    def _leg(self, **kw):
        base = dict(
            status="open", pair="SOL/USDT:USDT", symbol="SOL", side="long",
            strategy="ENSEMBLE_BREAKOUT", entry_price=100.0, sl_init=98.0,
            sl_price=98.0, tp=None, contracts=1.5,
            entry_order_id="e1", sl_order_id="s1", tp_order_id="",
        )
        base.update(kw)
        return {"legs": {"K1": base}, "decisions": {}}

    def test_mirrors_trailing_sl_ratchet_only(self) -> None:
        exd = _mock_executor()
        exd._fetch_order_status.return_value = "open"
        exd.ex.create_order.return_value = {"id": "s2"}
        exd._cancel_order_safe.return_value = (True, "canceled")
        state = self._leg()
        paper = _paper_trade(key="K1", sl_current=100.5, stop_kind="trailing")
        with patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.manage_legs(exd, state, paper)
        leg = state["legs"]["K1"]
        self.assertEqual(leg["sl_price"], 100.5)
        self.assertEqual(leg["sl_order_id"], "s2")

    def test_no_sync_when_paper_sl_worse(self) -> None:
        exd = _mock_executor()
        exd._fetch_order_status.return_value = "open"
        state = self._leg(sl_price=99.0)
        paper = _paper_trade(key="K1", sl_current=98.0)
        with patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.manage_legs(exd, state, paper)
        self.assertEqual(state["legs"]["K1"]["sl_price"], 99.0)
        exd.ex.create_order.assert_not_called()

    def test_mirror_close_when_paper_closed(self) -> None:
        exd = _mock_executor()
        exd._fetch_order_status.side_effect = lambda oid, *a, **kw: "closed" if oid == "c1" else "open"
        exd._cancel_order_safe.return_value = (True, "canceled")
        exd.ex.create_order.return_value = {"id": "c1"}
        state = self._leg()
        paper = _paper_trade(key="K1", status="closed", outcome="TIMEOUT_72H")
        with patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.manage_legs(exd, state, paper)
        self.assertEqual(state["legs"]["K1"]["status"], "closed_mirror")

    def test_sl_fill_marks_cooldown_only_for_initial_stop(self) -> None:
        exd = _mock_executor()
        exd._fetch_order_status.side_effect = lambda oid, sym, trigger=False: "closed" if trigger else "missing"
        exd._load_state.return_value = {}
        state = self._leg()  # sl_price == sl_init -> initial stop
        paper = _paper_trade(key="K1")
        with patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.manage_legs(exd, state, paper)
        self.assertEqual(state["legs"]["K1"]["status"], "closed_sl")
        exd._mark_sl_cooldown.assert_called_once()

    def test_trailing_sl_fill_does_not_mark_cooldown(self) -> None:
        exd = _mock_executor()
        exd._fetch_order_status.side_effect = lambda oid, sym, trigger=False: "closed" if trigger else "missing"
        state = self._leg(sl_price=100.5)  # sl != sl_init -> trailing/BE stop
        paper = _paper_trade(key="K1", sl_current=100.5)
        with patch.object(bridge, "append_audit"), patch.object(bridge, "telegram_send"):
            bridge.manage_legs(exd, state, paper)
        self.assertEqual(state["legs"]["K1"]["status"], "closed_sl")
        exd._mark_sl_cooldown.assert_not_called()


if __name__ == "__main__":
    unittest.main()
