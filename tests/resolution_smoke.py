"""Exercise actual browser canvas pixels without changing desktop scale or taking a lock."""
import os
from pathlib import Path
import socket
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='after-dark-resolution-') as directory:
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QPA_PLATFORMTHEME='generic',
               QT_QUICK_BACKEND='software', QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu --disable-dev-shm-usage',
               QTWEBENGINE_REMOTE_DEBUGGING=f'127.0.0.1:{port}', XDG_RUNTIME_DIR=directory)
    with open(Path(directory) / 'renderer.log', 'w+') as log:
        renderer = subprocess.Popen([str(root / 'build/omarchy-after-dark'), 'run', '--preview',
            '--assets', str(root), '--config', directory + '/settings.json', '--module', 'aqua',
            '--quit-after', '45000'], env=env, stdout=log, stderr=log)
        try:
            result = subprocess.run(['node', str(root / 'tests/resolution_probe.mjs'), str(port)],
                                    capture_output=True, text=True, timeout=30)
            log.seek(0)
            assert result.returncode == 0, result.stdout + result.stderr + log.read()[-2000:]
            print(result.stdout.strip())
        except subprocess.TimeoutExpired as error:
            log.seek(0)
            raise AssertionError('Browser scaling check timed out. Renderer log:\n' + log.read()[-5000:]) from error
        finally:
            if renderer.poll() is None:
                renderer.terminate()
            renderer.wait(timeout=5)
