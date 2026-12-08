"""Testy ulepszen 2026-07-12 (po serii 6 SL 10-11.07 na gate-trader):

  1. TP1 split sizing (gate_executor.split_tp1_contracts)
  2. SL cooldown per symbol+kierunek (gate_executor)
  3. Balance target cap + rr_fallback ban (real_trader_weex.build_trade_plan)
  4. Quality gate dla wszystkich playbookow + blok wejscia przy POC/VWAP
  5. Market kill-switch BTC dump/pump
"""
from __future__ import annotations

import json
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from v6_zones import gate_executor as ge
from v6_zones import real_trader_weex as trader


def _executor_no_api() -> ge.GateV61Executor:
    with patch.object(ge, "_load_gate_keys", side_effect=RuntimeError("no keys in test")):
        return ge.GateV61Executor()


MARKET = {"contractSize": 1.0, "precision": {"amount": 0}}


class Tp1SplitTests(unittest.TestCase):
    def test_split_half_when_feasible(self) -> None:
        ex = _executor_no_api()
        tp1, tp2 = ex.split_tp1_contracts(10.0, entry=10.0, market=MARKET)
        self.assertEqual(tp1, 5.0)
        self.assertEqual(tp2, 5.0)

    def test_no_split_when_part_below_min_notional(self) -> None:
        ex = _executor_no_api()
        # 1 kontrakt x $6: polowa (0 po floorze do step=1) -> infeasible
        tp1, tp2 = ex.split_tp1_contracts(1.0, entry=6.0, market=MARKET)
        self.assertEqual(tp1, 0.0)
        self.assertEqual(tp2, 1.0)

    def test_no_split_when_disabled(self) -> None:
        ex = _executor_no_api()
        with patch.object(ge, "TP1_ENABLE", False):
            tp1, tp2 = ex.split_tp1_contracts(10.0, entry=10.0, market=MARKET)
        self.assertEqual(tp1, 0.0)
        self.assertEqual(tp2, 10.0)


class SlCooldownTests(unittest.TestCase):
    def _with_tmp_state(self):
        import tempfile
        tmp = Path(tempfile.mkdtemp()) / "state.json"
        return patch.object(ge, "STATE_PATH", tmp), tmp

    def test_cooldown_active_after_mark(self) -> None:
        ctx, tmp = self._with_tmp_state()
        with ctx:
            ex = _executor_no_api()
            state = ex._load_state()
            ex._mark_sl_cooldown(state, "SOL/USDT:USDT", "long")
            ex._save_state(state)
            self.assertGreater(ex._sl_cooldown_active("SOL/USDT:USDT", "long"), 23.0)
            self.assertEqual(ex._sl_cooldown_active("SOL/USDT:USDT", "short"), 0.0)
            self.assertEqual(ex._sl_cooldown_active("LINK/USDT:USDT", "long"), 0.0)

    def test_cooldown_expires(self) -> None:
        ctx, tmp = self._with_tmp_state()
        with ctx:
            ex = _executor_no_api()
            state = ex._load_state()
            state.setdefault("sl_cooldown", {})["SOL/USDT:USDT|long"] = {
                "ts": time.time() - ge.SL_COOLDOWN_SEC - 60,
            }
            ex._save_state(state)
            self.assertEqual(ex._sl_cooldown_active("SOL/USDT:USDT", "long"), 0.0)


def _ctx(**kw) -> SimpleNamespace:
    base = dict(
        price=100.0, vwap=100.0, poc=100.0, vah=101.5, val=98.5, prev_poc=99.0,
        value_migration="up", price_location="inside_value", regime="balance",
        long_allowed=True, short_allowed=True, reason="test-ctx",
    )
    base.update(kw)
    return SimpleNamespace(**base)


class TradePlanTests(unittest.TestCase):
    def test_rr_fallback_banned(self) -> None:
        matched = SimpleNamespace(bottom=99.0, top=101.0)
        plan = trader.build_trade_plan("LONG", 100.0, 2.0, matched, [], context=None, playbook="PB4_REVERSAL_PROOF")
        self.assertIsNone(plan)

    def test_balance_caps_target_at_value_edge(self) -> None:
        # LONG w balance: strefa-target 4% wyzej odpada (cap = VAH), a sama VAH
        # jest za blisko na RR>=3 -> zero targetow -> None (zamiast fantazyjnego TP)
        matched = SimpleNamespace(bottom=99.8, top=100.0)
        far_zone = SimpleNamespace(type="bear", center=104.0, bottom=104.0, top=104.5)
        ctx = _ctx(regime="balance", vah=100.3, poc=None, vwap=None, val=None)
        plan = trader.build_trade_plan("LONG", 100.0, 0.1, matched, [far_zone], context=ctx, playbook="PB3_VALUE_ROTATION")
        self.assertIsNone(plan)

    def test_trend_regime_allows_far_structural_target(self) -> None:
        matched = SimpleNamespace(bottom=99.8, top=100.0)
        far_zone = SimpleNamespace(type="bear", center=104.0, bottom=104.0, top=104.5)
        ctx = _ctx(regime="bull_trend", price_location="above_value",
                   vah=None, val=None, poc=None, vwap=None)
        plan = trader.build_trade_plan("LONG", 100.0, 0.1, matched, [far_zone], context=ctx, playbook="PB2_TREND_FVG_RETEST")
        self.assertIsNotNone(plan)
        self.assertEqual(plan[4], "zone_bear")


class QualityGateTests(unittest.TestCase):
    def _matched(self, score=10.0, tools=5):
        return SimpleNamespace(score=score, n_tools=tools, sources=["vwap", "vp"])

    def test_blocks_entry_at_poc_for_pb3(self) -> None:
        ctx = _ctx(price=100.0, poc=100.05, vwap=102.0)
        ok, reason = trader.setup_quality_gate("SHORT", self._matched(), ctx, "PB3_VALUE_ROTATION")
        self.assertFalse(ok)
        self.assertIn("entry_at_poc", reason)

    def test_blocks_entry_at_vwap_for_pb4(self) -> None:
        ctx = _ctx(price=100.0, poc=105.0, vwap=100.1)
        ok, reason = trader.setup_quality_gate("SHORT", self._matched(), ctx, "PB4_REVERSAL_PROOF")
        self.assertFalse(ok)
        self.assertIn("entry_at_vwap", reason)

    def test_blocks_long_premium_without_up_migration_for_pb4(self) -> None:
        # dokladnie przypadek SOL 11.07 16:22 i HYPE 11.07 22:37
        # (transition+down lapie pierwsza regula — grunt ze PB4 juz NIE omija gate'u)
        ctx = _ctx(price=100.0, poc=97.0, vwap=98.0, price_location="above_value",
                   value_migration="down", regime="transition")
        ok, reason = trader.setup_quality_gate("LONG", self._matched(), ctx, "PB4_REVERSAL_PROOF")
        self.assertFalse(ok)
        self.assertIn("quality_blocks_long", reason)

    def test_allows_trend_entry_above_value_with_up_migration(self) -> None:
        ctx = _ctx(price=100.0, poc=97.0, vwap=98.0, price_location="above_value",
                   value_migration="up", regime="bull_trend")
        ok, reason = trader.setup_quality_gate("LONG", self._matched(), ctx, "PB1_TREND_VALUE_RETEST")
        self.assertTrue(ok, reason)


class KillSwitchTests(unittest.TestCase):
    def _executor_with_closes(self, closes):
        bars = [[i, c, c, c, c, 1.0] for i, c in enumerate(closes)]
        ex = SimpleNamespace(ex=SimpleNamespace(fetch_ohlcv=lambda *a, **k: bars))
        return ex

    def test_blocks_long_on_btc_dump(self) -> None:
        # 5 zamknietych swiec + 1 biezaca; ostatnia zamknieta -2% 1h
        ex = self._executor_with_closes([100, 100, 100, 100, 98, 98])
        blocked, reason = trader.market_killswitch(ex)
        self.assertEqual(blocked, "LONG")
        self.assertIn("btc_dump", reason)

    def test_blocks_short_on_btc_pump(self) -> None:
        ex = self._executor_with_closes([100, 100, 100, 100, 102, 102])
        blocked, reason = trader.market_killswitch(ex)
        self.assertEqual(blocked, "SHORT")

    def test_clear_on_quiet_market(self) -> None:
        ex = self._executor_with_closes([100, 100.2, 100.1, 100.3, 100.2, 100.2])
        blocked, reason = trader.market_killswitch(ex)
        self.assertIsNone(blocked)
        self.assertIn("killswitch_clear", reason)

    def test_fails_open_on_data_error(self) -> None:
        def boom(*a, **k):
            raise RuntimeError("api down")
        ex = SimpleNamespace(ex=SimpleNamespace(fetch_ohlcv=boom))
        blocked, reason = trader.market_killswitch(ex)
        self.assertIsNone(blocked)
        self.assertIn("killswitch_data_unavailable", reason)


if __name__ == "__main__":
    unittest.main()


class PerSystemLimitsTests(unittest.TestCase):
    def _with_tmp_state(self):
        import tempfile
        tmp = Path(tempfile.mkdtemp()) / "state.json"
        return patch.object(ge, "STATE_PATH", tmp)

    def test_managed_legs_cap_counts_own_legs_only(self) -> None:
        with self._with_tmp_state():
            ex = _executor_no_api()
            ex.count_mode = "managed_legs"
            ex.pnl_mode = "system_state"
            ex.max_open = 2
            state = ex._load_state()
            state.setdefault("legs", {})["a"] = {"status": "open"}
            state["legs"]["b"] = {"status": "open"}
            state["legs"]["c"] = {"status": "closed_sl"}
            ex._save_state(state)
            # fetch_positions NIE moze byc zrodlem cap — podstawiamy bombe
            with patch.object(ex, "open_positions_count_v61", side_effect=AssertionError("account-wide used")):
                with patch.object(ex, "get_open_position_side", return_value=None):
                    ok, reason = ex.guards_ok("LINK/USDT:USDT", "long")
            self.assertFalse(ok)
            self.assertIn("system_open_cap: 2 >= 2", reason)

    def test_provider_based_cap_and_dd(self) -> None:
        with self._with_tmp_state():
            ex = _executor_no_api()
            ex.max_open = 3
            ex.max_daily_dd = 15.0
            ex.open_count_provider = lambda: 1
            ex.daily_pnl_provider = lambda: -20.0
            ok, reason = ex.guards_ok("SOL/USDT:USDT", "long")
            self.assertFalse(ok)
            self.assertIn("daily DD halt", reason)
            ex.daily_pnl_provider = lambda: -3.0
            with patch.object(ex, "get_open_position_side", return_value=None):
                ok, reason = ex.guards_ok("SOL/USDT:USDT", "long")
            self.assertTrue(ok, reason)

    def test_estimate_leg_pnl_full_sl_and_tp1_be(self) -> None:
        leg = {"entry_price": 100.0, "original_sl_price": 98.0, "risk_usd": 3.0,
               "side": "long", "tp1_filled": False}
        pnl = ge.GateV61Executor._estimate_leg_pnl(leg, 98.0)
        self.assertAlmostEqual(pnl, -3.0)
        leg2 = {"entry_price": 100.0, "original_sl_price": 98.0, "risk_usd": 3.0,
                "side": "long", "tp1_filled": True, "tp1_price": 102.0,
                "contracts": 2.0, "tp1_contracts": 1.0}
        pnl2 = ge.GateV61Executor._estimate_leg_pnl(leg2, 100.0)  # BE stop reszty
        self.assertAlmostEqual(pnl2, 1.5)  # polowa pozycji +1R = +$1.5
