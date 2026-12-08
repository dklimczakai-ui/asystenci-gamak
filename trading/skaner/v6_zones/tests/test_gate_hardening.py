from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pandas as pd

from v6_zones import gate_executor as gate
from v6_zones import real_trader_weex as trader


class GateGuardTests(unittest.TestCase):
    def _executor(self) -> gate.GateV61Executor:
        ex = gate.GateV61Executor.__new__(gate.GateV61Executor)
        ex.max_daily_dd = 15.0
        ex.max_open = 2
        ex.risk_per_trade = 3.0
        ex.leverage = 10
        return ex

    def test_daily_pnl_unavailable_blocks_entry(self) -> None:
        ex = self._executor()
        ex.daily_pnl_usd = lambda: None
        ok, reason = ex.guards_ok("SOL/USDT:USDT", "long")
        self.assertFalse(ok)
        self.assertEqual(reason, "daily_pnl_unavailable")

    def test_new_symbol_uses_configured_max_open(self) -> None:
        ex = self._executor()
        ex.daily_pnl_usd = lambda: 0.0
        ex.get_open_position_side = lambda symbol: None
        ex.open_positions_count_v61 = lambda: 2
        ok, reason = ex.guards_ok("AVAX/USDT:USDT", "long")
        self.assertFalse(ok)
        self.assertEqual(reason, "system_open_cap: 2 >= 2")

    def test_same_side_add_bypasses_distinct_symbol_cap(self) -> None:
        ex = self._executor()
        ex.daily_pnl_usd = lambda: 0.0
        ex.get_open_position_side = lambda symbol: "long"
        ex._same_side_add_recent = lambda symbol, side: False
        ex.open_positions_count_v61 = Mock(side_effect=AssertionError("cap must not run for an add"))
        with patch.object(gate, "ALLOW_SAME_SIDE_ADD", True):
            ok, reason = ex.guards_ok("SOL/USDT:USDT", "long")
        self.assertTrue(ok)
        self.assertEqual(reason, "same_side_add_ok")


class GateExecutionPriceTests(unittest.TestCase):
    def _executor(self, exchange) -> gate.GateV61Executor:
        ex = gate.GateV61Executor.__new__(gate.GateV61Executor)
        ex.ex = exchange
        ex.max_daily_dd = 15.0
        ex.max_open = 2
        ex.risk_per_trade = 3.0
        ex.leverage = 10
        ex.guards_ok = lambda symbol, side: (True, "ok")
        ex.ensure_leverage = lambda symbol: None
        ex._mark_entry = lambda symbol, side: None
        return ex

    def test_quote_rr_below_min_rejects_before_market_order(self) -> None:
        exchange = Mock()
        exchange.load_markets.return_value = None
        exchange.market.return_value = {"contractSize": 1.0, "precision": {}}
        exchange.fetch_ticker.return_value = {"last": 6.713}
        ex = self._executor(exchange)

        result = ex.place_short(
            "AVAX/USDT:USDT",
            sl=6.7479225,
            tp=6.618852395242152,
            planned_entry=6.731,
            min_rr=3.0,
        )

        self.assertFalse(result.success)
        self.assertEqual(result.skip_reason, "execution_rr")
        self.assertAlmostEqual(result.actual_rr, 2.696, places=3)
        exchange.create_order.assert_not_called()

    def test_post_fill_rr_below_min_autocloses_new_amount(self) -> None:
        exchange = Mock()
        exchange.load_markets.return_value = None
        exchange.market.return_value = {"contractSize": 1.0, "precision": {}}
        exchange.fetch_ticker.return_value = {"last": 80.92}
        exchange.create_order.side_effect = [
            {"id": "entry-1", "average": 80.95},
            {"id": "abort-1"},
        ]
        ex = self._executor(exchange)

        result = ex.place_long(
            "SOL/USDT:USDT",
            sl=80.3252,
            tp=82.7044,
            planned_entry=80.92,
            min_rr=3.0,
        )

        self.assertFalse(result.success)
        self.assertEqual(result.skip_reason, "post_fill_execution_rr")
        self.assertAlmostEqual(result.entry_price, 80.95)
        self.assertAlmostEqual(result.actual_rr, 2.808, places=3)
        self.assertEqual(exchange.create_order.call_count, 2)
        self.assertTrue(exchange.create_order.call_args_list[1].kwargs["params"]["reduceOnly"])


class GatePositionManagerTests(unittest.TestCase):
    def test_new_managed_leg_moves_stop_to_break_even_at_one_r(self) -> None:
        exchange = Mock()
        exchange.fetch_ticker.return_value = {"last": 102.1}
        exchange.create_order.return_value = {"id": "sl-be-1"}
        exchange.cancel_order.return_value = {"id": "sl-old", "status": "canceled"}
        ex = gate.GateV61Executor.__new__(gate.GateV61Executor)
        ex.ex = exchange
        state = {
            "entries": {},
            "legs": {
                "entry-1": {
                    "status": "open",
                    "symbol": "SOL/USDT:USDT",
                    "side": "long",
                    "entry_price": 100.0,
                    "original_sl_price": 98.0,
                    "sl_price": 98.0,
                    "tp_price": 106.0,
                    "contracts": 2.0,
                    "sl_order_id": "sl-old",
                    "tp_order_id": "tp-old",
                    "be_moved": False,
                }
            },
        }
        saved = []
        ex._load_state = lambda: state
        ex._save_state = lambda value: saved.append(value)
        ex._fetch_order_status = lambda order_id, symbol, trigger=False: "open"
        ex.get_open_position_side = lambda symbol: "long"

        events = ex.manage_open_legs()

        leg = state["legs"]["entry-1"]
        self.assertTrue(leg["be_moved"])
        self.assertEqual(leg["sl_price"], 100.0)
        self.assertEqual(leg["sl_order_id"], "sl-be-1")
        self.assertEqual(events[0]["action"], "position_break_even")
        self.assertEqual(exchange.create_order.call_args.kwargs["params"]["stopLossPrice"], 100.0)
        self.assertEqual(exchange.cancel_order.call_args.args[0], "sl-old")
        self.assertTrue(exchange.cancel_order.call_args.args[2]["trigger"])
        self.assertEqual(len(saved), 1)

    def test_legacy_state_without_managed_legs_is_untouched(self) -> None:
        ex = gate.GateV61Executor.__new__(gate.GateV61Executor)
        ex.ex = Mock()
        state = {"entries": {"SOL/USDT:USDT|long": {"ts": 1}}}
        ex._load_state = lambda: state
        ex._save_state = Mock()

        events = ex.manage_open_legs()

        self.assertEqual(events, [])
        ex._save_state.assert_not_called()
        ex.ex.fetch_ticker.assert_not_called()


class StrategyHardeningTests(unittest.TestCase):
    def test_pb3_without_structural_target_has_no_fallback(self) -> None:
        matched = SimpleNamespace(bottom=99.0, top=101.0)
        plan = trader.build_trade_plan(
            "LONG", 100.0, 2.0, matched, [], context=None,
            playbook="PB3_VALUE_ROTATION",
        )
        self.assertIsNone(plan)

    def test_rr_fallback_banned_for_all_playbooks(self) -> None:
        # 2026-07-12: rr_fallback zbanowany — bez strukturalnego targetu nie ma trade'u
        # (2/6 realnych wejsc 10-11.07 mialo target rr_fallback, oba SL)
        matched = SimpleNamespace(bottom=99.0, top=101.0)
        plan = trader.build_trade_plan(
            "LONG", 100.0, 2.0, matched, [], context=None,
            playbook="PB2_TREND_FVG_RETEST",
        )
        self.assertIsNone(plan)

    def test_stalk_hard_blocks_disallowed_auction_context(self) -> None:
        timestamps = pd.date_range("2026-07-01", periods=80, freq="h", tz="UTC")
        df_1h = pd.DataFrame({
            "ts": timestamps,
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0,
            "volume": 1.0,
        })
        df_1d = df_1h.copy()
        df_ltf = df_1h.copy()
        matched = SimpleNamespace(
            type="bear", center=100.0, top=101.0, bottom=99.0,
            score=8.0, n_tools=4, sources=["fvg", "vwap"],
        )
        context = SimpleNamespace(
            reason="short not allowed",
            to_dict=lambda: {"short_allowed": False},
        )
        bias = SimpleNamespace(to_dict=lambda: {"trend_1h": "up"})
        audit = Mock()

        with (
            patch.object(trader, "fetch_klines_weex", side_effect=[df_1h, df_1d, df_ltf]),
            patch.object(trader, "update_paper_outcomes", return_value=[]),
            patch.object(trader, "_atr", return_value=pd.Series([1.0] * len(df_1h))),
            patch.object(trader, "build_confluence_map", return_value=[matched]),
            patch.object(trader, "choose_stalk_zone", return_value=matched),
            patch.object(trader, "build_auction_context", return_value=context),
            patch.object(trader, "build_market_bias", return_value=bias),
            patch.object(trader, "auction_gate", return_value=(False, "context_blocks_short")),
            patch.object(trader, "append_audit", audit),
        ):
            result = trader.evaluate_symbol_stalk("AVAX", object())

        self.assertEqual(result["action"], "skip")
        self.assertEqual(result["reason"], "context_blocks_short")
        self.assertEqual(audit.call_args.args[0]["action"], "skip_auction_gate")


if __name__ == "__main__":
    unittest.main()
