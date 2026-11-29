#!/usr/bin/env python3
"""Place one native player on each selected output using Omarchy's workspace conventions."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import random
import re
import shlex
import subprocess
import sys
import time
from capture import CaptureSession
from lockintegration import LOCK_ID


def output(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout.strip()


def dispatch(lua, legacy, *args):
    result = subprocess.run(['hyprctl', 'dispatch', lua], capture_output=True)
    if result.returncode:
        subprocess.run(['hyprctl', 'dispatch', legacy, *args], check=True, capture_output=True)


def workspace_for(monitor):
    name = monitor['name']
    if not re.fullmatch(r'[A-Za-z0-9_.:-]+', name):
        raise ValueError('Unsupported output name: ' + name)
    workspace = monitor.get('specialWorkspace', {}).get('name') or ''
    # Workspace rules are parsed before the shell command, so arbitrary rule
    # delimiters must never be accepted as part of a workspace name.
    return workspace if re.fullmatch(r'[A-Za-z0-9_.:-]+', workspace) else 'special:screensaver-' + name


def idle_activation_policy():
    """Keep Omarchy's stay-awake state authoritative and inspect the actual lock override."""
    state = json.loads(output('omarchy-shell', 'idle', 'status'))
    if not isinstance(state, dict) or not isinstance(state.get('enabled'), bool):
        raise ValueError('Cannot determine Omarchy idle state; no screensaver was started.')
    if not state['enabled']:
        return 'disabled'
    plugins = json.loads(output('omarchy', 'plugin', 'list', '--json'))
    if not isinstance(plugins, list) or any(not isinstance(plugin, dict) for plugin in plugins):
        raise ValueError('Cannot determine the lock override; no screensaver was started.')
    matches = [plugin for plugin in plugins if plugin.get('id') == LOCK_ID]
    if len(matches) > 1 or (matches and not isinstance(matches[0].get('enabled'), bool)):
        raise ValueError('Cannot determine the lock override; no screensaver was started.')
    return 'lock' if matches and matches[0]['enabled'] else 'screensaver'


def secure_idle_lock():
    # The native command also locks password managers and restores keyboard layout.
    # Its last shell command can mask an IPC failure, so verify the secure surface.
    subprocess.run(['omarchy-system-lock'], check=True)
    deadline = time.monotonic() + 5
    while True:
        state = json.loads(output('omarchy-shell', 'lock', 'status'))
        if not isinstance(state, dict):
            raise ValueError('Cannot confirm the native session lock; no unlocked screensaver was started.')
        if state.get('secure') is True:
            return
        if state.get('passwordPam') is False or time.monotonic() >= deadline:
            raise ValueError('The native session lock did not become secure; no unlocked screensaver was started.')
        time.sleep(0.05)


def saver_selection(binary, common, args):
    config = json.loads(output(binary, 'settings', '--json', *common))
    modules = json.loads(output(binary, 'list', '--json', *common))
    selected = args.module or config['selected']
    if config['playback']['shuffle'] and not args.preview and not args.module:
        selected = random.choice([module['id'] for module in modules if module['kind'] != 'css'])
    module = next((module for module in modules if module['id'] == selected), None)
    if module is None:
        raise ValueError('Unknown screensaver: ' + selected)
    return config, module, selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--idle', action='store_true', help='Lock on idle when the After Dark lock overlay is enabled')
    parser.add_argument('--config')
    parser.add_argument('--assets')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--module')
    args = parser.parse_args()
    try:
        binary = os.environ.get('OMARCHY_AFTER_DARK_BINARY', 'omarchy-after-dark')
        common = (['--config', args.config] if args.config else []) + (['--assets', args.assets] if args.assets else [])
        if args.preview:
            config, module, selected = saver_selection(binary, common, args)
            capture_screen = config['playback'].get('realScreen', False) and module.get('usesDesktop', False)
            targets = []
            if capture_screen:
                monitors = json.loads(output('hyprctl', 'monitors', '-j'))
                targets = [next((m for m in monitors if m.get('focused')), monitors[0])]
            with CaptureSession(targets, capture_screen) as capture:
                capture_args = capture.arguments(targets[0]['name']) if targets else []
                subprocess.run([binary, 'run', '--preview', '--audio-owner', '--module', selected, *common, *capture_args], check=True)
            return 0
        if not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE'):
            raise ValueError('Automatic launch requires a running Hyprland session. Use the fullscreen preview outside Hyprland.')
        lock_path = Path(os.environ['XDG_RUNTIME_DIR']) / 'omarchy-after-dark-launch.lock'
        with lock_path.open('w') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return 0
            if output('omarchy-shell', 'lock', 'isLocked') == 'true':
                return 0
            off = subprocess.run(['omarchy-toggle-enabled', 'screensaver-off'], capture_output=True).returncode == 0
            if off and not args.force:
                return 0
            if args.idle:
                policy = idle_activation_policy()
                if policy == 'disabled':
                    return 0
                if policy == 'lock':
                    secure_idle_lock()
                    return 0
            # Secure idle activation above must not depend on saver assets or a
            # capture succeeding. The native lock overlay handles its own fallback.
            config, module, selected = saver_selection(binary, common, args)
            capture_screen = config['playback'].get('realScreen', False) and module.get('usesDesktop', False)
            if any(c.get('class') == 'org.omarchy.screensaver' for c in json.loads(output('hyprctl', 'clients', '-j'))):
                return 0
            monitors = json.loads(output('hyprctl', 'monitors', '-j'))
            focused = next((m for m in monitors if m.get('focused')), monitors[0])
            targets = monitors if config['playback']['allMonitors'] else [focused]
            def clients_running():
                return sum(c.get('class') == 'org.omarchy.screensaver'
                           for c in json.loads(output('hyprctl', 'clients', '-j')))
            capture = CaptureSession(targets, capture_screen)
            try:
                capture.__enter__()
                for i, monitor in enumerate(targets):
                    if i and not clients_running():
                        return 0
                    name = monitor['name']
                    workspace = workspace_for(monitor)
                    dispatch('hl.dsp.focus({ monitor = ' + json.dumps(name) + ' })', 'focusmonitor', name)
                    argv = [binary, 'run', '--app-id', 'org.omarchy.screensaver', '--module', selected, *common]
                    argv += capture.arguments(name)
                    if i == 0:
                        argv.append('--audio-owner')
                    command = '[' + 'workspace ' + workspace + '] ' + shlex.join(argv)
                    # A quoted Lua string handles every path without Lua long-bracket delimiter collisions.
                    dispatch('hl.dsp.exec_cmd(' + json.dumps(command) + ')', 'exec', command)
                    deadline = time.monotonic() + 8
                    while time.monotonic() < deadline:
                        clients = json.loads(output('hyprctl', 'clients', '-j'))
                        if sum(c.get('class') == 'org.omarchy.screensaver' for c in clients) >= i + 1:
                            break
                        time.sleep(0.05)
                    else:
                        raise ValueError('A fullscreen player did not appear. Check the player and Qt WebEngine installation.')
                # Keep the launch lock until every output closes. The final focus
                # restoration must happen after Hyprland empties those workspaces.
                name = focused['name']
                dispatch('hl.dsp.focus({ monitor = ' + json.dumps(name) + ' })', 'focusmonitor', name)
                while clients_running():
                    time.sleep(0.2)
            finally:
                capture.__exit__(None, None, None)
                name = focused['name']
                dispatch('hl.dsp.focus({ monitor = ' + json.dumps(name) + ' })', 'focusmonitor', name)
    except (OSError, ValueError, KeyError, IndexError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
