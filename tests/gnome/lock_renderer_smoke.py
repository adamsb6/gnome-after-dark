"""Integration check: a private compositor produces changing PNGs and exits.

This never locks or draws on the live desktop. Needs a runtime permitting local
D-Bus/Wayland sockets, plus Mutter, GTK4 and WebKitGTK 6.
"""
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'gnome'))
from core import DEFAULTS

with tempfile.TemporaryDirectory(prefix='after-dark-lock-smoke-') as directory:
    folder = Path(directory)
    config = folder / 'settings.json'
    config.write_text(json.dumps(dict(DEFAULTS, selected='toasters')))
    output = folder / 'frames'
    output.mkdir(mode=0o700)
    log = folder / 'renderer.log'
    with log.open('w') as stream:
        process = subprocess.Popen([sys.executable, str(ROOT / 'gnome/lock_renderer.py'),
                                    '--output', str(output), '--config', str(config),
                                    '--width', '3440', '--height', '1440',
                                    '--scale', os.environ.get('AFTER_DARK_TEST_SCALE', '1')],
                                   stdout=stream, stderr=stream)
        try:
            frames = set()
            deadline = time.monotonic() + 40
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise AssertionError('Renderer exited: ' + log.read_text())
                (output / 'lease').touch()
                frame = output / 'frame.png'
                if frame.exists():
                    image = frame.read_bytes()
                    assert image[:8] == b'\x89PNG\r\n\x1a\n'
                    assert struct.unpack('>II', image[16:24]) == (3440, 1440)
                    frames.add(hashlib.sha256(image).digest())
                    if len(frames) >= 3:
                        break
                time.sleep(.2)
            assert len(frames) >= 3, 'No changing animation frames: ' + log.read_text()
        finally:
            process.send_signal(signal.SIGTERM)
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise AssertionError('Renderer did not stop after SIGTERM')
    print('ok — private compositor produces changing frames and shuts down')
