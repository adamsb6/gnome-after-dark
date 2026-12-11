"""Run lock-display checks in a disposable GNOME Shell, never the live session.

Needs GNOME Shell, its schema/runtime dependencies and a password-enabled local
account. The test-only driver permits Eval solely on the isolated private bus.
It is never copied into the real user's extensions directory.
"""
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import gi
from gi.repository import Gio, GLib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'gnome'))
from core import DEFAULTS
UUID = 'gnome-after-dark@adamsb6.github.io'
version = re.search(r'\d+', subprocess.check_output(['gnome-shell', '--version'], text=True))[0]
output = Path(os.environ.get('AFTER_DARK_TEST_OUTPUT', '/tmp/gnome-after-dark-lock-shell'))
output.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='after-dark-shell-smoke-', ignore_cleanup_errors=True) as temporary:
    base = Path(temporary)
    runtime = base / 'runtime'
    runtime.mkdir(mode=0o700)
    extensions = base / 'data/gnome-shell/extensions'
    extension = extensions / UUID
    shutil.copytree(ROOT / 'gnome/extension', extension)
    config = base / 'settings.json'
    config.write_text(json.dumps(dict(DEFAULTS, selected='toasters')))
    (extension / 'installation.json').write_text(json.dumps({
        'renderer': str(ROOT / 'gnome/lock_renderer.py'), 'config': str(config)}))
    driver = extensions / 'test-driver@local'
    driver.mkdir()
    (driver / 'metadata.json').write_text(json.dumps({
        'uuid': driver.name, 'name': 'Isolated test driver', 'description': 'Private test only',
        'shell-version': [version], 'session-modes': ['user', 'unlock-dialog']}))
    (driver / 'extension.js').write_text("""
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
export default class Driver extends Extension {
    enable() { global.context.unsafe_mode = true; }
    disable() { global.context.unsafe_mode = false; }
}
""")
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), XDG_DATA_HOME=str(base / 'data'),
               XDG_CONFIG_HOME=str(base / 'config'), GSETTINGS_BACKEND='keyfile',
               LIBGL_ALWAYS_SOFTWARE='1')
    for key in ['DISPLAY', 'WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS']:
        env.pop(key, None)
    subprocess.run(['gsettings', 'set', 'org.gnome.shell', 'enabled-extensions',
                    str([UUID, driver.name])], env=env, check=True)
    startup = base / 'start.py'
    startup.write_text("import os,pathlib\npathlib.Path(__file__).with_name('bus').write_text(os.environ['DBUS_SESSION_BUS_ADDRESS'])\nos.execvp('gnome-shell',['gnome-shell','--headless','--no-x11','--virtual-monitor=1280x720','--virtual-monitor=1024x768','--wayland-display=lock-smoke'])\n")
    with (output / 'shell.log').open('w') as log:
        process = subprocess.Popen(['dbus-run-session', '--', sys.executable, str(startup)],
                                   env=env, stdout=log, stderr=log, start_new_session=True)
        bus = None
        def evaluate(script):
            success, value = bus.call_sync('org.gnome.Shell', '/org/gnome/Shell',
                'org.gnome.Shell', 'Eval', GLib.Variant('(s)', (script,)), None,
                Gio.DBusCallFlags.NONE, 3000, None).unpack()
            if not success:
                raise RuntimeError(value)
            return json.loads(value) if value else None
        def wait_for(check, timeout=20):
            deadline = time.monotonic() + timeout
            last = None
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise AssertionError('Test Shell exited; see ' + str(output / 'shell.log'))
                try:
                    last = check()
                    if last:
                        return last
                except (GLib.Error, RuntimeError) as error:
                    last = str(error)
                time.sleep(.2)
            raise AssertionError(f'Timed out: {last}')
        state_script = f'''(()=>{{const e=Main.extensionManager.lookup({json.dumps(UUID)}).stateObj;
return {{locked:Main.screenShield.locked,active:Main.screenShield.active,
actors:e._actors.length, visible:e._actors.map(a=>a.visible),woken:e._woken,
frame:e._streams?.map(s=>s._etag).join(),directory:e._streams?.[0]?._directory,
panel:Main.layoutManager.panelBox.opacity,controls:e._controls?.opacity, dimensions:e._streams?.map(s=>[s._width,s._height]),lightbox:Main.screenShield._shortLightbox.visible,
prompt:Main.screenShield._dialog?._promptBox.visible}};}})()'''
        results = []
        try:
            wait_for(lambda: (base / 'bus').exists())
            bus = Gio.DBusConnection.new_for_address_sync((base / 'bus').read_text(),
                Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
                None, None)
            wait_for(lambda: evaluate('!Main.layoutManager._startingUp'))
            # Never update LockedHint on the real logind session from a nested Shell.
            evaluate('Main.screenShield._loginSession = null; Main.overview.hide(); Main.screenShield.lock(false); true')
            state = wait_for(lambda: (s if (s := evaluate(state_script))['woken'] and s['actors'] == 2 and all(s['visible']) else None))
            assert state['locked'] and state['active'] and all(state['visible']) and not state['lightbox'], state
            first = state['frame']
            wait_for(lambda: evaluate(state_script)['frame'] != first)
            assert state['controls'] == 0 and state['panel'] == 0, state
            assert state['dimensions'] == [[1280,720],[1024,768]], state
            results.append({'twoMonitorNativeResolutionLockPlayback': True, 'controlsHidden': True})
            bus.call_sync('org.gnome.Shell.Screenshot', '/org/gnome/Shell/Screenshot',
                'org.gnome.Shell.Screenshot', 'Screenshot',
                GLib.Variant('(bbs)', (False, False, str(output / 'locked.png'))), None,
                Gio.DBusCallFlags.NONE, 5000, None)
            evaluate('global._testKeyboard = global.stage.context.get_backend().get_default_seat().create_virtual_device(imports.gi.Clutter.InputDeviceType.KEYBOARD_DEVICE); global._testKeyboard.notify_keyval(imports.gi.GLib.get_monotonic_time(), imports.gi.Clutter.KEY_x, imports.gi.Clutter.KeyState.PRESSED); global._testKeyboard.notify_keyval(imports.gi.GLib.get_monotonic_time(), imports.gi.Clutter.KEY_x, imports.gi.Clutter.KeyState.RELEASED); true')
            try:
                wait_for(lambda: (s := evaluate(state_script))['prompt'] and s['actors'] == 0)
            except AssertionError:
                print(evaluate(state_script), flush=True)
                print(evaluate('String(global.stage.key_focus)'), flush=True)
                raise
            assert evaluate('Main.screenShield._dialog._stack.get_parent().opacity') == 255
            assert evaluate(state_script)['panel'] == 255
            assert evaluate(state_script)['locked']
            wait_for(lambda: evaluate("Main.screenShield._dialog._authPrompt._entry.text === 'x'"))
            results.append({'nativeUnlockPromptAvailableWhileLocked': True, 'firstKeyReachesPasswordEntry': True})
            config.write_text(json.dumps(dict(DEFAULTS, showOnLock=False)))
            wait_for(lambda: evaluate(f'!Main.extensionManager.lookup({json.dumps(UUID)}).stateObj._attempted'))
            assert evaluate(state_script)['locked']
            results.append({'offRestoresNativeBackground': True})
            config.write_text(json.dumps(dict(DEFAULTS, allMonitors=False)))
            wait_for(lambda: evaluate(state_script)['actors'] == 1 and evaluate(state_script)['woken'])
            results.append({'primaryMonitorOnly': True})
            evaluate(f'Main.extensionManager.lookup({json.dumps(UUID)}).stateObj._streams[0]._process.send_signal(15); true')
            wait_for(lambda: evaluate(state_script)['actors'] == 0, timeout=25)
            assert evaluate(state_script)['locked']
            results.append({'rendererFailureRestoresNativeLockedBackground': True})
            config.write_text(json.dumps(dict(DEFAULTS, showOnLock=False)))
            wait_for(lambda: evaluate(f'!Main.extensionManager.lookup({json.dumps(UUID)}).stateObj._attempted'))
            config.write_text(json.dumps(dict(DEFAULTS, allMonitors=False)))
            wait_for(lambda: evaluate(state_script)['actors'] == 1 and evaluate(state_script)['woken'])
            # Simulate a completed native authentication transition in this test
            # instance only; no password is supplied and no live session is unlocked.
            directory = evaluate(state_script)['directory']
            evaluate('Main.screenShield.deactivate(false); true')
            wait_for(lambda: not evaluate(state_script)['locked'])
            wait_for(lambda: not Path(directory).exists())
            assert evaluate(state_script)['actors'] == 0
            results.append({'unlockRemovesActorsAndRendererFiles': True})
            (output / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
            print(json.dumps(results, indent=2))
        finally:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
