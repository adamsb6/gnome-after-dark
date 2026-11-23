"""Verify locked playback using synthetic pixels without taking a real session lock."""
import base64
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import select
import time
import zlib

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'desktop'))
from capture import CaptureSession


def chunk(name, data):
    return struct.pack('!I', len(data)) + name + data + struct.pack('!I', zlib.crc32(name + data))


png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', 32, 32, 8, 2, 0, 0, 0))
png += chunk(b'IDAT', zlib.compress((b'\x00' + b'\x24\x68\xac' * 32) * 32)) + chunk(b'IEND', b'')
with tempfile.TemporaryDirectory(prefix='after-dark-renderer-') as runtime:
    with CaptureSession([{'name': 'test'}], True, runtime=runtime, capture=lambda _: png) as capture:
        result = subprocess.run([str(root / 'build/omarchy-after-dark'), 'render-lock', '--assets', str(root),
            '--config', runtime + '/settings.json', '--module', 'puzzle', '--width', '640', '--height', '480',
            '--scale', '1.6', '--quit-after', '2600', *capture.arguments('test')], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        frames = [base64.b64decode(line.split(b',', 1)[1]) for line in result.stdout.splitlines()
                  if line.startswith(b'data:image/png;base64,')]
        assert result.returncode == 0, result.stderr.decode()[-2000:]
        assert len(frames) >= 5 and all(frame.startswith(b'\x89PNG\r\n\x1a\n') for frame in frames)
        assert all(struct.unpack('!II', frame[16:24]) == (1024, 768) for frame in frames), 'Fractional display scale was lost'
        assert os.listdir(capture.directory.name) == ['frame.sock']
        assert not capture.frames, 'Native renderer did not consume the one-shot frame'
        print('ok — locked renderer streams valid frames and consumes memory-only desktop capture')

    process = subprocess.Popen([str(root / 'build/omarchy-after-dark'), 'render-lock', '--assets', str(root),
        '--config', runtime + '/settings.json', '--module', 'starry-night', '--width', '1800', '--height', '1200',
        '--scale', '1.6', '--frame-requests'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        time.sleep(1)
        assert not select.select([process.stdout], [], [], 0.1)[0], 'Renderer produced an unrequested frame'
        for _ in range(3):
            process.stdin.write(b'frame\n'); process.stdin.flush()
            assert select.select([process.stdout], [], [], 10)[0], 'Renderer did not answer the frame request'
            line = process.stdout.readline()
            assert line.startswith(b'data:image/png;base64,')
            frame = base64.b64decode(line.split(b',', 1)[1])
            assert struct.unpack('!II', frame[16:24]) == (2880, 1920), 'Native display pixels were downscaled'
            assert len(frame) < 1024 * 1024, 'Sparse stars were sent without useful PNG compression'
            assert not select.select([process.stdout], [], [], 0.1)[0], 'Renderer queued additional frames'
        print('ok — Starry Night retains native 2880×1920 pixels and requests bound the frame queue')
    finally:
        process.terminate()
        process.communicate(timeout=10)

    legacy = subprocess.run([str(root / 'build/omarchy-after-dark'), 'render-lock', '--assets', str(root),
        '--config', runtime + '/settings.json', '--module', 'starry-night', '--width', '640', '--height', '480',
        '--quit-after', '1200'], capture_output=True, timeout=15)
    assert legacy.returncode == 0, legacy.stderr.decode()[-2000:]
    assert any(line.startswith(b'data:image/jpeg;base64,') for line in legacy.stdout.splitlines()), 'An overlay kept alive during upgrade would stop displaying frames'
    print('ok — overlays retained by Omarchy during upgrade still receive their legacy JPEG format')
