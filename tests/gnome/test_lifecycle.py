"""State-machine regressions independent of a display server."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'gnome'))
from core import DEFAULTS
from app import Application, IDLE, LOCK, SESSION, GLib


class Harness:
    def __init__(self):
        self.store = SimpleNamespace(data=dict(copy.deepcopy(DEFAULTS), enabled=True))
        self.players = []
        self.calls = []
        self.launches = []
        self.errors = []
        self.busy = True
        self.idle_latched = False
        self.launch_generation = 0
        self.active_watch = 0
        self.preferences = None
        self.holds = 0

    def call(self, *args):
        self.calls.append(args)

    def report(self, error):
        self.errors.append(error)

    def launch(self, settings):
        self.launches.append(settings)

    def stop(self):
        Application.stop(self)

    def inhibited_result(self, *args):
        Application.inhibited_result(self, *args)

    def watch_added(self, *args):
        Application.watch_added(self, *args)

    def hold(self):
        self.holds += 1

    def release(self):
        self.holds -= 1


class LifecycleTests(unittest.TestCase):
    @patch("app.lock_timeout", return_value=120)
    def test_inhibitors_and_idle_threshold(self, _timeout):
        h = Harness()
        Application.idle_result(h, (119000,), None)
        self.assertFalse(h.calls)
        Application.idle_result(h, (120000,), None)
        self.assertEqual(h.calls[-1][:2], (SESSION, 'IsInhibited'))
        Application.inhibited_result(h, (True,), None)
        self.assertFalse(h.launches)
        Application.inhibited_result(h, (False,), None)
        self.assertFalse(h.launches)
        self.assertEqual(h.calls[-1][:2], (LOCK, 'Lock'))
        self.assertTrue(h.idle_latched)
        h.calls.clear()
        Application.idle_result(h, (150000,), None)
        self.assertFalse(h.calls)

    @patch("app.lock_timeout", return_value=0)
    def test_disabled_native_lock_never_shows_unlocked_saver(self, _timeout):
        h = Harness()
        Application.idle_result(h, (999999999,), None)
        self.assertFalse(h.calls)
        self.assertFalse(h.launches)

    @patch("app.Gio.Settings.new")
    def test_native_settings_are_the_only_timer(self, settings):
        from app import lock_timeout
        session = SimpleNamespace(get_uint=lambda key: 300)
        saver = SimpleNamespace(get_uint=lambda key: 60, get_boolean=lambda key: True)
        settings.side_effect = lambda schema: session if schema.endswith('.session') else saver
        self.assertEqual(lock_timeout(), 360)
        saver.get_boolean = lambda key: False
        self.assertEqual(lock_timeout(), 0)

    def test_missing_idle_service_fails_closed(self):
        h = Harness()
        Application.idle_result(h, None, RuntimeError('service disappeared'))
        self.assertEqual(len(h.errors), 1)
        self.assertFalse(h.busy)
        self.assertTrue(h.idle_latched)

    def test_stop_cancels_inflight_launch(self):
        h = Harness()
        Application.launch(h, h.store.data)
        self.assertEqual(h.holds, 1)
        self.assertEqual(h.calls[0][:2], (LOCK, 'GetActive'))
        h.stop()
        h.calls[0][-1]((False,), None)
        self.assertEqual(h.holds, 0)
        self.assertFalse(h.players)
        self.assertFalse(h.launch_pending)

    def test_locked_session_cannot_start_player(self):
        h = Harness()
        Application.launch(h, h.store.data)
        h.calls[0][-1]((True,), None)
        self.assertEqual(h.holds, 0)
        self.assertFalse(h.players)

    def test_late_activity_watch_removed(self):
        h = Harness()
        Application.watch_added(h, (42,), None)
        self.assertEqual(h.calls[-1][:2], (IDLE, 'RemoveWatch'))
        self.assertEqual(h.calls[-1][2].unpack(), (42,))


if __name__ == '__main__':
    unittest.main()
