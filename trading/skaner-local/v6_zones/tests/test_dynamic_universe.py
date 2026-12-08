from __future__ import annotations

import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from v6_zones import market_universe as universe
from v6_zones import of_state_writer as writer
from v6_zones import orderflow_live
from v6_zones import real_trader_weex as trader


def market(symbol: str, *, launch_time: int, contract_type: str = "", active: bool = True) -> dict:
    return {
        "base": symbol,
        "id": f"{symbol}_USDT",
        "symbol": f"{symbol}/USDT:USDT",
        "swap": True,
        "linear": True,
        "quote": "USDT",
        "settle": "USDT",
        "active": active,
        "contractSize": 0.1,
        "info": {
            "status": "trading" if active else "delisted",
            "launch_time": launch_time,
            "contract_type": contract_type,
            "quanto_multiplier": "0.1",
        },
    }


def ticker(symbol: str, *, volume: float, bid: float, ask: float, change: float = 0.0) -> dict:
    return {
        "symbol": f"{symbol}/USDT:USDT",
        "quoteVolume": volume,
        "bid": bid,
        "ask": ask,
        "last": (bid + ask) / 2,
        "percentage": change,
        "info": {},
    }


class UniverseSelectionTests(unittest.TestCase):
    def test_filters_non_crypto_new_illiquid_and_wide_markets(self) -> None:
        now = 2_000_000_000
        old = now - 365 * 86_400
        new = now - 10 * 86_400
        markets = {
            "BTC": market("BTC", launch_time=old),
            "SOL": market("SOL", launch_time=old),
            "NEW": market("NEW", launch_time=new),
            "LOW": market("LOW", launch_time=old),
            "WIDE": market("WIDE", launch_time=old),
            "XAU": market("XAU", launch_time=old, contract_type="metals"),
            "DOGE": market("DOGE", launch_time=old),
        }
        tickers = {
            "BTC/USDT:USDT": ticker("BTC", volume=100_000_000, bid=100.00, ask=100.01, change=-6.0),
            "SOL/USDT:USDT": ticker("SOL", volume=20_000_000, bid=50.00, ask=50.01),
            "NEW/USDT:USDT": ticker("NEW", volume=30_000_000, bid=10.00, ask=10.001),
            "LOW/USDT:USDT": ticker("LOW", volume=100_000, bid=10.00, ask=10.001),
            "WIDE/USDT:USDT": ticker("WIDE", volume=30_000_000, bid=10.00, ask=10.20),
            "XAU/USDT:USDT": ticker("XAU", volume=30_000_000, bid=100.00, ask=100.01),
            "DOGE/USDT:USDT": ticker("DOGE", volume=30_000_000, bid=1.00, ask=1.0001),
        }
        policy = universe.UniversePolicy(min_symbols=1)

        result = universe.build_universe(markets, tickers, policy, now_ts=now)

        self.assertEqual([row["symbol"] for row in result["selected"]], ["BTC", "SOL"])
        self.assertEqual(result["selected"][0]["liquidity_rank"], 1)
        self.assertEqual(result["rejected"]["too_new_or_unknown_age"], 1)
        self.assertEqual(result["rejected"]["low_volume"], 1)
        self.assertEqual(result["rejected"]["wide_spread"], 1)
        self.assertEqual(result["rejected"]["non_crypto_contract"], 1)
        self.assertEqual(result["rejected"]["meme_btc_selloff_or_unknown"], 1)

    def test_resolve_uses_last_good_state_when_gate_refresh_fails(self) -> None:
        now = 2_000_000_000
        policy = universe.UniversePolicy(min_symbols=1, refresh_seconds=10)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "universe.json"
            universe.save_state(path, {
                "updated_ts": now - 100,
                "selected": [{"symbol": "BTC", "contract": "BTC_USDT"}],
                "orderflow_watch": [],
            })
            exchange = SimpleNamespace(
                load_markets=lambda: (_ for _ in ()).throw(RuntimeError("offline")),
            )

            selected, status = universe.resolve_universe(exchange, policy, path, now_ts=now)

            self.assertEqual(selected[0]["symbol"], "BTC")
            self.assertEqual(status["source"], "stale_cache")

    def test_orderflow_watch_is_ranked_limited_and_expires(self) -> None:
        policy = universe.UniversePolicy(
            min_symbols=1,
            orderflow_max_symbols=2,
            orderflow_watch_ttl_seconds=60,
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "universe.json"
            universe.save_state(path, {
                "updated_ts": 1000,
                "selected": [
                    {"symbol": "BTC", "contract": "BTC_USDT", "contract_size": 0.001, "liquidity_rank": 1},
                    {"symbol": "SOL", "contract": "SOL_USDT", "contract_size": 1, "liquidity_rank": 2},
                    {"symbol": "AVAX", "contract": "AVAX_USDT", "contract_size": 1, "liquidity_rank": 3},
                ],
                "orderflow_watch": [],
            })

            watch = universe.update_orderflow_watch(path, ["AVAX", "SOL", "BTC"], policy, now_ts=1000)
            self.assertEqual([row["symbol"] for row in watch], ["BTC", "SOL"])
            expired = universe.update_orderflow_watch(path, [], policy, now_ts=1061)
            self.assertEqual(expired, [])


class GateOrderFlowTests(unittest.TestCase):
    def test_subscription_sync_removes_retired_markets(self) -> None:
        class FakeWebSocket:
            def __init__(self) -> None:
                self.messages: list[dict] = []

            async def send(self, raw: str) -> None:
                self.messages.append(json.loads(raw))

        websocket = FakeWebSocket()
        states = {"SOL_USDT": writer.SymbolState("SOL", "SOL_USDT", 1.0)}
        active = {"SOL_USDT"}
        desired = {
            "AAVE_USDT": {
                "symbol": "AAVE",
                "contract": "AAVE_USDT",
                "contract_size": 0.01,
            }
        }

        with patch.object(writer, "desired_markets", return_value=desired):
            active = asyncio.run(writer.sync_subscriptions(websocket, states, active))

        self.assertEqual(active, {"AAVE_USDT"})
        self.assertEqual(set(states), {"AAVE_USDT"})
        self.assertEqual([message["event"] for message in websocket.messages], ["unsubscribe", "subscribe"])

    def test_gate_contract_size_is_included_in_notional(self) -> None:
        state = writer.SymbolState("BTC", "BTC_USDT", contract_size=0.1)
        now_ms = int(time.time() * 1000)
        for index in range(30):
            signed = 2 if index < 20 else -2
            state.record_gate_trade(now_ms - index * 1000, 100.0, signed)
        state.connection_ok = True

        snapshot = state.snapshot()

        self.assertEqual(snapshot["source"], "gate_futures_trades")
        self.assertEqual(snapshot["of_5m"]["trades"], 30)
        self.assertAlmostEqual(snapshot["of_5m"]["vol"], 600.0)
        self.assertAlmostEqual(snapshot["of_5m"]["cvd_ratio"], 1 / 3, places=3)

    def test_normalized_gate_allows_confirmed_long(self) -> None:
        state = {
            "source": "gate_futures_trades",
            "connection_ok": True,
            "of_5m": {
                "trades": 50, "vol": 25_000, "cvd_ratio": 0.20,
                "taker_buy_ratio": 0.60, "whale_net_ratio": 0.10,
            },
            "of_15m": {"cvd_ratio": 0.10},
            "aggressive_flow_ratio_60s": 0.61,
            "absorption_score_5m": 1.0,
        }
        allowed, reason = orderflow_live.of_gate(state, "LONG", 7.0)
        self.assertTrue(allowed)
        self.assertIn("gate_long_of_trigger", reason)

    def test_normalized_gate_rejects_warmup_and_adverse_whales(self) -> None:
        warming = {
            "source": "gate_futures_trades", "connection_ok": True,
            "of_5m": {"trades": 2, "vol": 100, "cvd_ratio": 0.5},
            "of_15m": {"cvd_ratio": 0.0},
        }
        self.assertEqual(orderflow_live.of_gate(warming, "LONG", 9.0)[1].split()[0], "of_warming_up")

        adverse = {
            "source": "gate_futures_trades", "connection_ok": True,
            "of_5m": {
                "trades": 100, "vol": 50_000, "cvd_ratio": -0.40,
                "taker_buy_ratio": 0.30, "whale_net_ratio": -0.60,
            },
            "of_15m": {"cvd_ratio": -0.20},
            "aggressive_flow_ratio_60s": 0.30,
            "absorption_score_5m": 2.0,
        }
        allowed, reason = orderflow_live.of_gate(adverse, "LONG", 9.0)
        self.assertFalse(allowed)
        self.assertIn("whale_dump", reason)

        zero_aggression = {
            "source": "gate_futures_trades", "connection_ok": True,
            "of_5m": {
                "trades": 100, "vol": 50_000, "cvd_ratio": 0.10,
                "taker_buy_ratio": 0.55, "whale_net_ratio": 0.0,
            },
            "of_15m": {"cvd_ratio": 0.0},
            "aggressive_flow_ratio_60s": 0.0,
            "absorption_score_5m": 0.0,
        }
        allowed, reason = orderflow_live.of_gate(zero_aggression, "LONG", 9.0)
        self.assertFalse(allowed)
        self.assertIn("sell_flow", reason)

    def test_reader_marks_snapshot_stale_when_last_trade_is_old(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SOL.json"
            path.write_text(json.dumps({
                "ts_ms": int(time.time() * 1000),
                "freshness_sec": 999,
                "connection_ok": True,
            }), encoding="utf-8")
            with patch.object(orderflow_live, "OF_DIR", Path(tmp)):
                state = orderflow_live.load_of_state("SOL")
        self.assertTrue(state["_stale"])


class CandidateRankingTests(unittest.TestCase):
    def candidate(self, symbol: str, score: float, tools: int, rr: float, liquidity_rank: int) -> trader.PreparedTrade:
        matched = SimpleNamespace(score=score, n_tools=tools)
        return trader.PreparedTrade(
            symbol=symbol,
            direction="LONG",
            entry=100,
            sl=99,
            tp=100 + rr,
            rr=rr,
            matched=matched,
            of_reason="ok",
            of_state={},
            context=None,
            playbook="PB1",
            target_source="zone",
            market_bias=None,
            route=None,
            market_meta={"liquidity_rank": liquidity_rank, "spread_bps": 1.0},
        )

    def test_setup_quality_wins_before_liquidity(self) -> None:
        candidates = [
            self.candidate("BTC", 6.0, 4, 5.0, 1),
            self.candidate("SOL", 8.0, 4, 3.0, 2),
            self.candidate("AVAX", 8.0, 5, 3.0, 3),
        ]
        candidates.sort(key=lambda item: item.rank_key())
        self.assertEqual([item.symbol for item in candidates], ["AVAX", "SOL", "BTC"])

    def test_run_once_scans_all_then_executes_in_rank_order(self) -> None:
        fake_executor = SimpleNamespace(
            api_key="loaded",
            ex=object(),
            manage_open_legs=lambda: [],
        )
        markets = [
            {"symbol": "BTC", "liquidity_rank": 1, "spread_bps": 0.1},
            {"symbol": "SOL", "liquidity_rank": 2, "spread_bps": 1.0},
        ]
        candidates = {
            "BTC": self.candidate("BTC", 6.0, 4, 5.0, 1),
            "SOL": self.candidate("SOL", 8.0, 4, 3.0, 2),
        }
        execution_order: list[str] = []

        def execute(candidate, executor, rank):
            execution_order.append(candidate.symbol)
            return {"symbol": candidate.symbol, "action": "executed", "candidate_rank": rank}

        with (
            patch("v6_zones.gate_executor.GateV61Executor", return_value=fake_executor),
            patch.object(trader, "EXECUTION_MODE", "real"),
            patch.object(trader, "V61_VENUE", "gate"),
            patch.object(trader, "SCAN_MODE", "stalk"),
            patch.object(trader, "resolve_universe", return_value=(markets, {"source": "gate", "age_sec": 0, "error": ""})),
            patch.object(trader, "evaluate_symbol_stalk", side_effect=lambda symbol, executor, **kwargs: candidates[symbol]),
            patch.object(trader, "update_orderflow_watch", return_value=[]),
            patch.object(trader, "execute_prepared", side_effect=execute),
            patch.object(trader, "append_audit"),
            patch.object(trader, "telegram_send"),
        ):
            result = trader.run_once()

        self.assertEqual(execution_order, ["SOL", "BTC"])
        self.assertEqual([row["symbol"] for row in result["ranked_candidates"]], ["SOL", "BTC"])
        self.assertEqual(result["universe"]["selected_count"], 2)

    def test_guard_precheck_defers_without_registering_idea(self) -> None:
        candidate = self.candidate("BTC", 8.0, 5, 4.0, 1)
        fake_executor = SimpleNamespace(guards_ok=lambda pair, side: (False, "total_open_cap"))
        with (
            patch.object(trader, "EXECUTION_MODE", "real"),
            patch.object(trader, "V61_VENUE", "gate"),
            patch.object(trader, "append_audit"),
            patch.object(trader, "execute_plan") as execute_plan,
        ):
            result = trader.execute_prepared(candidate, fake_executor, 1)

        self.assertEqual(result["action"], "deferred")
        execute_plan.assert_not_called()


if __name__ == "__main__":
    unittest.main()
