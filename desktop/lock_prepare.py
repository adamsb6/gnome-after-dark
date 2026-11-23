"""Prepare a shared locked-session selection and optional transient captures."""
import argparse
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import threading
from capture import CaptureSession

parser = argparse.ArgumentParser()
parser.add_argument('--assets', required=True)
args = parser.parse_args()
stop = threading.Event()
signal.signal(signal.SIGTERM, lambda *_: stop.set())
signal.signal(signal.SIGINT, lambda *_: stop.set())
session = {'ready': True, 'frames': {}}
capture = None
try:
    config = json.loads(subprocess.check_output(['omarchy-after-dark', 'settings', '--json'], text=True))
    modules = json.loads((Path(args.assets) / 'desktop/catalog.json').read_text())['modules']
    selected = config['selected']
    if config['playback']['shuffle']:
        selected = secrets.choice([m['id'] for m in modules if m['kind'] != 'css'])
    module = next(m for m in modules if m['id'] == selected)
    session['module'] = selected
    monitors = json.loads(subprocess.check_output(['hyprctl', 'monitors', '-j'], text=True))
    session['audioOwner'] = next((m['name'] for m in monitors if m.get('focused')), monitors[0]['name'])
    if config['playback'].get('realScreen', False) and module.get('usesDesktop', False):
        capture = CaptureSession(monitors, True, timeout=0.35)
        capture.__enter__()
        session.update(socket=capture.path, frames=dict(capture.tokens))
except Exception:
    # Capturing or rendering must never delay or prevent the actual session lock.
    if capture:
        capture.__exit__(None, None, None)
        capture = None
finally:
    print(json.dumps(session), flush=True)
try:
    stop.wait()
finally:
    if capture:
        capture.__exit__(None, None, None)
