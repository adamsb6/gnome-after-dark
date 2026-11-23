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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--config')
    parser.add_argument('--assets')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--module')
    args = parser.parse_args()
    try:
        binary = os.environ.get('OMARCHY_AFTER_DARK_BINARY', 'omarchy-after-dark')
        common = (['--config', args.config] if args.config else []) + (['--assets', args.assets] if args.assets else [])
        config = json.loads(output(binary, 'settings', '--json', *common))
        modules = json.loads(output(binary, 'list', '--json', *common))
        selected = args.module or config['selected']
        if config['playback']['shuffle'] and not args.preview and not args.module:
            selected = random.choice([m['id'] for m in modules if m['kind'] != 'css'])
        module = next((m for m in modules if m['id'] == selected), None)
        if module is None:
            raise ValueError('Unknown screensaver: ' + selected)
        capture_screen = config['playback'].get('realScreen', False) and module.get('usesDesktop', False)
        if args.preview:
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
