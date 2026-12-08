import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

PROJECT = Path(r'C:\Users\klimc\Desktop\Asystenci\trading\skaner-local')
sys.path[:0] = [str(PROJECT / '.deps'), str(PROJECT)]
spec = importlib.util.spec_from_file_location('local_runner', Path(__file__).with_name('run_local.py'))
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
writer_path = Path(__file__).with_name('of_state_writer.py')
if not writer_path.exists():
    writer_path = Path(__file__).parent / 'v6_zones' / 'of_state_writer.py'
spec = importlib.util.spec_from_file_location('writer_candidate', writer_path)
writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writer)
from v6_zones import shadow_evaluator as evaluator, crowding_poller as crowding
from v6_zones import orderflow_live, shadow_paper_tracker


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(evaluator, '_gate_public', return_value=Mock()))
        self.evaluate = self.stack.enter_context(patch.object(evaluator, 'evaluate_symbol'))
        self.stack.enter_context(patch.object(shadow_paper_tracker, 'write_report'))
        self.crowd = self.stack.enter_context(patch.object(crowding, 'read_crowding', return_value=None))
        self.poll = self.stack.enter_context(patch.object(crowding, 'poll_symbol'))
        self.flow = self.stack.enter_context(patch.object(orderflow_live, 'load_of_state', return_value={'connection_ok': True}))
        self.stack.enter_context(patch.object(runner, 'publish', side_effect=lambda status, symbols, errors, **kw: dict(status=status, errors=errors, **kw)))

    def test_failed_crowding_retries_next_scan_and_warning_persists(self):
        first = runner.scan(['BTC'], True)
        second = runner.scan(['BTC'], False)
        self.assertEqual(self.poll.call_count, 2)
        for health in (first, second):
            self.assertEqual(health['status'], 'wymaga uwagi')
            self.assertEqual(health['crowding_ready'], 0)
            self.assertIn('funding/OI', health['errors'][0])

    def test_recovery_clears_warning_after_successful_poll(self):
        self.crowd.side_effect = [None, {'connection_ok': True, 'oi_sufficient': False}]
        health = runner.scan(['BTC'], False)
        self.poll.assert_called_once_with('BTC', 'BTC_USDT')
        self.assertEqual(health['status'], 'działa')
        self.assertEqual(health['crowding_ready'], 1)
        self.assertEqual(health['oi_sufficient'], 0)

    def test_healthy_crowding_waits_for_hourly_refresh(self):
        self.crowd.return_value = {'connection_ok': True}
        runner.scan(['BTC'], False)
        self.poll.assert_not_called()
        runner.scan(['BTC'], True)
        self.poll.assert_called_once()

    def test_stale_or_disconnected_flow_is_not_healthy(self):
        self.crowd.return_value = {'connection_ok': True}
        for flow in (None, {'connection_ok': False}, {'connection_ok': True, '_stale': True}):
            with self.subTest(flow=flow):
                self.flow.return_value = flow
                health = runner.scan(['BTC'], False)
                self.assertEqual(health['status'], 'wymaga uwagi')
                self.assertEqual(health['of_ready'], 0)

    def test_scan_error_remains_visible_with_healthy_feeds(self):
        self.crowd.return_value = {'connection_ok': True}
        self.evaluate.side_effect = RuntimeError('offline')
        health = runner.scan(['BTC'], False)
        self.assertEqual(health['status'], 'wymaga uwagi')
        self.assertIn('offline', health['errors'][0])


class LocalRuntimeTests(unittest.TestCase):
    def test_second_instance_cannot_acquire_guard(self):
        guard = runner.acquire_guard(0)
        try:
            with self.assertRaises(OSError):
                runner.acquire_guard(guard.getsockname()[1])
        finally:
            guard.close()

    def test_stale_health_is_reported_without_mutating_saved_state(self):
        now = datetime.now(timezone.utc)
        health = dict(status='działa', updated_at=(now-timedelta(minutes=11)).isoformat())
        self.assertIn('brak świeżego', runner.checked_health(health, now)['status'])
        self.assertEqual(health['status'], 'działa')
        health['updated_at'] = now.isoformat()
        self.assertEqual(runner.checked_health(health, now)['status'], 'działa')
        health['status'] = 'zatrzymany'
        self.assertEqual(runner.checked_health(health, now+timedelta(days=1))['status'], 'zatrzymany')

    def test_atomic_replace_retries_only_transient_permission_error(self):
        source = Mock()
        source.replace.side_effect = [PermissionError(), None]
        with patch.object(runner.time, 'sleep'):
            runner.replace_with_retry(source, 'target')
        self.assertEqual(source.replace.call_count, 2)
        source.replace.side_effect = PermissionError()
        with patch.object(runner.time, 'sleep'), self.assertRaises(PermissionError):
            runner.replace_with_retry(source, 'target')

    def test_writer_recovers_from_file_lock_and_keeps_valid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = Path.replace
            attempts = []
            def replace(path, target):
                attempts.append(path)
                if len(attempts) == 1:
                    raise PermissionError('temporary file lock')
                return original(path, target)
            with patch.object(writer, 'OUT_DIR', Path(tmp)), patch.object(Path, 'replace', replace), patch.object(writer.time, 'sleep'):
                writer.atomic_dump('BTC', {'connection_ok': True})
            self.assertTrue(json.loads((Path(tmp)/'BTC.json').read_text())['connection_ok'])
            self.assertEqual(len(attempts), 2)

    def test_panel_includes_stale_status_detection(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner, 'ROOT', Path(tmp)):
            runner.panel(dict(status='działa', updated_at=datetime.now(timezone.utc).isoformat(), symbols=['BTC'], pid=1), {})
            panel = (Path(tmp)/'PANEL.html').read_text(encoding='utf-8')
            self.assertIn('checkFreshness();', panel)
            self.assertIn('Date.now() - updatedAt', panel)


if __name__ == '__main__':
    unittest.main(verbosity=2)
