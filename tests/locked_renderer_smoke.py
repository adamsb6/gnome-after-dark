"""Verify locked playback using synthetic pixels without taking a real session lock."""
import base64
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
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
            '--quit-after', '2600', *capture.arguments('test')], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        frames = [base64.b64decode(line.split(b',', 1)[1]) for line in result.stdout.splitlines()
                  if line.startswith(b'data:image/jpeg;base64,')]
        assert result.returncode == 0, result.stderr.decode()[-2000:]
        assert len(frames) >= 5 and all(frame.startswith(b'\xff\xd8') for frame in frames)
        assert os.listdir(capture.directory.name) == ['frame.sock']
        assert not capture.frames, 'Native renderer did not consume the one-shot frame'
        print('ok — locked renderer streams valid frames and consumes memory-only desktop capture')
