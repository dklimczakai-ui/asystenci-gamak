import unittest
from unittest.mock import Mock, patch

from v6_zones.gate_executor import GateV61Executor
from v6_zones import real_trader_shadow as bridge


class RecoveryTests(unittest.TestCase):
    def test_break_even_retries_after_transient_failure(self):
        ex = GateV61Executor.__new__(GateV61Executor)
        ex.ex = Mock()
        ex.ex.create_order.side_effect = [RuntimeError('temporary'), {'id': 'new-sl'}]
        ex._cancel_order_safe = Mock(return_value=(True, 'canceled'))
        ex.get_open_position_side = lambda s: 'long'
        ex._fetch_order_status = lambda oid, *a, **kw: 'closed' if oid == 'tp1' else 'open'
        leg = dict(status='open', symbol='SOL/USDT:USDT', side='long',
                   entry_price=100, original_sl_price=98, sl_price=98,
                   sl_order_id='sl', tp_order_id='tp', tp1_order_id='tp1',
                   tp1_price=102, contracts=2, tp2_contracts=1)
        state = {'legs': {'leg': leg}}
        ex._load_state = lambda: state
        ex._save_state = Mock()
        first = ex.manage_open_legs()
        self.assertTrue(leg['tp1_filled'])
        self.assertFalse(leg.get('be_moved', False))
        ex._cancel_order_safe.assert_not_called()
        second = ex.manage_open_legs()
        self.assertTrue(leg['be_moved'])
        self.assertEqual(ex.ex.create_order.call_count, 2)
        self.assertEqual(ex.ex.create_order.call_args.kwargs['amount'], 1)
        self.assertEqual(sum(e['action'] == 'position_tp1_filled' for e in first + second), 1)

    def setup_bridge(self):
        ex = Mock()
        ex._fetch_order_status.side_effect = lambda oid, *a, **kw: 'closed' if oid == 'close' else 'open'
        ex._cancel_order_safe.return_value = (True, 'canceled')
        leg = dict(status='open', pair='SOL/USDT:USDT', side='long', contracts=1,
                   sl_order_id='sl', tp_order_id='tp', entry_price=100, sl_init=98)
        return ex, leg, {'legs': {'K': leg}}, {'K': {'status': 'closed', 'outcome': 'TIMEOUT'}}

    @patch.object(bridge, 'telegram_send')
    @patch.object(bridge, 'append_audit')
    def test_failed_close_keeps_stops_and_retries(self, *_):
        ex, leg, state, paper = self.setup_bridge()
        ex.ex.create_order.side_effect = [RuntimeError('temporary'), {'id': 'close'}]
        bridge.manage_legs(ex, state, paper)
        ex._cancel_order_safe.assert_not_called()
        self.assertEqual(leg['status'], 'open')
        self.assertTrue(leg['close_pending'])
        bridge.manage_legs(ex, state, paper)
        self.assertEqual(leg['status'], 'closed_mirror')
        self.assertEqual(ex.ex.create_order.call_count, 2)
        self.assertEqual(ex._cancel_order_safe.call_count, 2)

    @patch.object(bridge, 'telegram_send')
    @patch.object(bridge, 'append_audit')
    def test_pending_close_is_checked_without_duplicate_order(self, *_):
        ex, leg, state, paper = self.setup_bridge()
        ex.ex.create_order.return_value = {'id': 'close'}
        ex._fetch_order_status.side_effect = None
        ex._fetch_order_status.return_value = 'open'
        bridge.manage_legs(ex, state, paper)
        bridge.manage_legs(ex, state, paper)
        self.assertEqual(ex.ex.create_order.call_count, 1)
        ex._cancel_order_safe.assert_not_called()
        self.assertEqual(leg['status'], 'open')

    @patch.object(bridge, 'append_audit')
    def test_missing_paper_does_not_liquidate(self, *_):
        ex, leg, state, paper = self.setup_bridge()
        bridge.manage_legs(ex, state, {})
        ex.ex.create_order.assert_not_called()
        ex._cancel_order_safe.assert_not_called()

    def test_pending_exit_blocks_new_entries(self):
        ex, leg, state, paper = self.setup_bridge()
        leg['close_pending'] = True
        bridge.open_new_legs(ex, state, {'new': {'status': 'open'}})
        ex.ex.fetch_ticker.assert_not_called()

    @patch.object(bridge, 'telegram_send')
    @patch.object(bridge, 'append_audit')
    def test_stop_fill_clears_pending_mirror_exit(self, *_):
        ex, leg, state, paper = self.setup_bridge()
        leg.update(close_pending=True, close_order_id='close', sl_price=98)
        ex._load_state.return_value = {}
        ex._fetch_order_status.side_effect = lambda oid, *a, **kw: 'closed' if oid == 'sl' else 'open'
        bridge.manage_legs(ex, state, paper)
        self.assertEqual(leg['status'], 'closed_sl')
        self.assertFalse(leg['close_pending'])
        ex._cancel_order_safe.assert_any_call('close', leg['pair'], trigger=False)


if __name__ == '__main__':
    unittest.main()
