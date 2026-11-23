import socket
import struct
import sys
import tempfile
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from capture import CaptureSession


class CaptureTests(unittest.TestCase):
    def test_disabled_never_captures_or_creates_files(self):
        with CaptureSession([{'name': 'DP-1'}], False, capture=lambda _: self.fail('Capture must stay opt-in')) as session:
            self.assertEqual(session.arguments('DP-1'), [])
            self.assertIsNone(session.directory)

    def test_private_one_shot_transport_and_cleanup(self):
        frame = b'\x89PNG\r\n\x1a\n' + b'private pixels'
        with tempfile.TemporaryDirectory() as runtime:
            with CaptureSession([{'name': 'DP-1'}], True, runtime=runtime, capture=lambda _: frame) as session:
                self.assertEqual([p.name for p in Path(session.directory.name).iterdir()], ['frame.sock'])
                self.assertEqual(Path(session.path).stat().st_mode & 0o777, 0o600)
                def receive(token):
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                        client.connect(session.path); client.sendall(token.encode() + b'\n')
                        header = client.recv(4)
                        size = struct.unpack('!I', header)[0]
                        data = b''
                        while len(data) < size:
                            data += client.recv(size - len(data))
                        return data
                self.assertEqual(receive('wrong'), b'')
                token = session.tokens['DP-1']
                self.assertEqual(receive(token), frame)
                self.assertEqual(receive(token), b'')
                directory = session.directory.name
            self.assertFalse(Path(directory).exists())
            self.assertFalse(session.frames)

    def test_rejects_invalid_capture_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as runtime:
            with self.assertRaises(ValueError):
                with CaptureSession([{'name': 'DP-1'}], True, runtime=runtime, capture=lambda _: b'not PNG'):
                    self.fail('Invalid capture was accepted')
            self.assertEqual(list(Path(runtime).iterdir()), [])
