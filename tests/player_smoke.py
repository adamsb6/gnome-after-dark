"""Exercise the real fullscreen clients and shared dismissal without using the desktop."""
import os
from pathlib import Path
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='after-dark-player-') as directory:
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QPA_PLATFORMTHEME='generic',
               QT_QUICK_BACKEND='software', QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu', XDG_RUNTIME_DIR=directory)
    argv = [str(root / 'build/omarchy-after-dark'), 'run', '--app-id', 'org.omarchy.screensaver',
            '--config', directory + '/settings.json', '--assets', str(root)]
    with open(directory + '/primary.log', 'w+') as log:
        started = time.monotonic()
        first = subprocess.Popen([*argv, '--quit-after', '9000'], env=env, stdout=log, stderr=log)
        second = None
        try:
            deadline = time.monotonic() + 5
            while not list(Path(directory).glob('*.sock')):
                if first.poll() is not None or time.monotonic() >= deadline:
                    log.seek(0)
                    raise AssertionError('Primary client did not start: ' + log.read())
                time.sleep(0.05)
            second = subprocess.Popen([*argv, '--quit-after', '1200'], env=env, stdout=log, stderr=log)
            assert second.wait(timeout=6) == 0
            assert first.wait(timeout=3) == 0
            assert time.monotonic() - started < 8, 'Clients did not dismiss together'
            print('ok — independent fullscreen clients dismiss together')
        finally:
            for process in [first, second]:
                if process is not None and process.poll() is None:
                    process.terminate()
                    process.wait(timeout=3)
