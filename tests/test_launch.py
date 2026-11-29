import importlib.util
from pathlib import Path
import unittest
import sys
import contextlib
import io
import json
import os
import subprocess
import tempfile
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))

spec = importlib.util.spec_from_file_location('launch', Path(__file__).resolve().parents[1] / 'desktop/launch.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)


class LaunchTests(unittest.TestCase):
    def run_launcher(self, arguments, *, plugins=None, enabled=True, off=False,
                     states=None, lock_error=False, locked=False, clock=None):
        calls = []
        plugins = [{'id': launch.LOCK_ID, 'enabled': True}] if plugins is None else plugins
        states = list(states or [{'secure': True}])
        clients = [[], [{'class': 'org.omarchy.screensaver'}], []]
        config = {'selected': 'test', 'playback': {'shuffle': False, 'realScreen': False, 'allMonitors': True}}

        def output(*args):
            calls.append(args)
            if args[:2] == ('omarchy-after-dark', 'settings'): return json.dumps(config)
            if args[:2] == ('omarchy-after-dark', 'list'): return json.dumps([{'id': 'test', 'kind': 'ripped', 'usesDesktop': False}])
            if args == ('omarchy-shell', 'lock', 'isLocked'): return 'true' if locked else 'false'
            if args == ('omarchy-shell', 'idle', 'status'): return json.dumps({'enabled': enabled})
            if args == ('omarchy', 'plugin', 'list', '--json'): return json.dumps(plugins)
            if args == ('omarchy-shell', 'lock', 'status'):
                value = states.pop(0) if len(states) > 1 else states[0]
                return json.dumps(value)
            if args == ('hyprctl', 'clients', '-j'): return json.dumps(clients.pop(0) if clients else [])
            if args == ('hyprctl', 'monitors', '-j'): return json.dumps([{'name': 'eDP-1', 'focused': True}])
            raise AssertionError('Unexpected external command: ' + repr(args))

        def run(args, **kwargs):
            if args == ['omarchy-toggle-enabled', 'screensaver-off']:
                return subprocess.CompletedProcess(args, 0 if off else 1)
            if args == ['omarchy-system-lock']:
                if lock_error: raise subprocess.CalledProcessError(1, args)
                return subprocess.CompletedProcess(args, 0)
            if args[:2] == ['omarchy-after-dark', 'run'] and '--preview' in args:
                return subprocess.CompletedProcess(args, 0)
            raise AssertionError('Unexpected subprocess: ' + repr(args))

        capture = mock.MagicMock(); capture.arguments.return_value = []
        capture.__enter__.return_value = capture
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict(os.environ, {'HYPRLAND_INSTANCE_SIGNATURE': 'test', 'XDG_RUNTIME_DIR': directory,
                                                            'OMARCHY_AFTER_DARK_BINARY': 'omarchy-after-dark'}))
            stack.enter_context(mock.patch.object(sys, 'argv', ['launch.py', *arguments]))
            stack.enter_context(mock.patch.object(launch, 'output', side_effect=output))
            subprocess_run = stack.enter_context(mock.patch.object(launch.subprocess, 'run', side_effect=run))
            dispatch = stack.enter_context(mock.patch.object(launch, 'dispatch'))
            captures = stack.enter_context(mock.patch.object(launch, 'CaptureSession', return_value=capture))
            stack.enter_context(mock.patch.object(launch.time, 'sleep'))
            if clock is not None:
                stack.enter_context(mock.patch.object(launch.time, 'monotonic', side_effect=clock))
            stack.enter_context(contextlib.redirect_stderr(stderr))
            result = launch.main()
        return result, calls, subprocess_run, dispatch, captures, stderr.getvalue()

    def test_idle_with_lock_override_waits_for_native_security(self):
        result, calls, commands, dispatch, capture, error = self.run_launcher(
            ['--idle'], states=[{'requested': True, 'secure': False}, {'secure': True}])
        self.assertEqual(result, 0, error)
        self.assertEqual(sum(call.args[0] == ['omarchy-system-lock'] for call in commands.call_args_list), 1)
        self.assertEqual(calls.count(('omarchy-shell', 'lock', 'status')), 2)
        self.assertFalse(any(command[0] == 'omarchy-after-dark' for command in calls),
                         'A missing catalog or saver asset must not delay secure idle locking')
        dispatch.assert_not_called(); capture.assert_not_called()

    def test_idle_without_lock_override_uses_existing_fullscreen_launcher(self):
        for plugins in [[], [{'id': launch.LOCK_ID, 'enabled': False}]]:
            result, calls, commands, dispatch, capture, error = self.run_launcher(['--idle'], plugins=plugins)
            self.assertEqual(result, 0, error)
            self.assertTrue(any('org.omarchy.screensaver' in str(call) for call in dispatch.call_args_list))
            self.assertNotIn(mock.call(['omarchy-system-lock'], check=True), commands.call_args_list)
            capture.assert_called_once()

    def test_manual_launch_and_preview_do_not_request_a_lock(self):
        for arguments in [[], ['--force'], ['--preview'], ['--preview', '--idle']]:
            result, calls, commands, dispatch, capture, error = self.run_launcher(arguments)
            self.assertEqual(result, 0, error)
            self.assertNotIn(('omarchy', 'plugin', 'list', '--json'), calls)
            self.assertNotIn(mock.call(['omarchy-system-lock'], check=True), commands.call_args_list)

    def test_idle_preserves_stay_awake_screensaver_off_and_existing_lock(self):
        for options in [{'enabled': False}, {'off': True}, {'locked': True}]:
            result, calls, commands, dispatch, capture, error = self.run_launcher(['--idle'], **options)
            self.assertEqual(result, 0, error)
            self.assertNotIn(mock.call(['omarchy-system-lock'], check=True), commands.call_args_list)
            dispatch.assert_not_called(); capture.assert_not_called()

    def test_failed_lock_never_falls_back_to_an_unlocked_saver(self):
        cases = [dict(lock_error=True), dict(states=[{'passwordPam': False, 'secure': False}]),
                 dict(states=[{'secure': False}], clock=[0, 10])]
        for options in cases:
            result, calls, commands, dispatch, capture, error = self.run_launcher(['--idle'], **options)
            self.assertEqual(result, 1)
            self.assertTrue(error)
            dispatch.assert_not_called(); capture.assert_not_called()

    def test_invalid_lock_override_state_does_not_show_an_unlocked_saver(self):
        for plugins in [{}, [{'id': launch.LOCK_ID, 'enabled': 'false'}],
                        [{'id': launch.LOCK_ID, 'enabled': True}, {'id': launch.LOCK_ID, 'enabled': True}]]:
            result, calls, commands, dispatch, capture, error = self.run_launcher(['--idle'], plugins=plugins)
            self.assertEqual(result, 1)
            dispatch.assert_not_called(); capture.assert_not_called()

    def test_preserves_an_existing_special_workspace(self):
        self.assertEqual(launch.workspace_for({'name': 'eDP-1', 'specialWorkspace': {'name': 'special:scratchpad'}}), 'special:scratchpad')

    def test_uses_a_safe_workspace_for_complex_names(self):
        self.assertEqual(launch.workspace_for({'name': 'DP-2', 'specialWorkspace': {'name': 'special:work space'}}), 'special:screensaver-DP-2')
        self.assertEqual(launch.workspace_for({'name': 'DP-2', 'specialWorkspace': {'name': 'special:x]; touch /tmp/nope'}}), 'special:screensaver-DP-2')

    def test_rejects_an_output_with_rule_delimiters(self):
        with self.assertRaises(ValueError):
            launch.workspace_for({'name': 'DP-1]; arbitrary command'})


if __name__ == '__main__':
    unittest.main()
