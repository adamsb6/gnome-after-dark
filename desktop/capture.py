"""Transfer one-shot desktop frames over a private socket; captured pixels never touch disk."""
import os
from pathlib import Path
import secrets
import socket
import struct
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

MAX_FRAME = 64 * 1024 * 1024


class CaptureSession:
    def __init__(self, monitors=(), enabled=False, runtime=None, capture=None, timeout=3):
        self.path = ''
        self.tokens = {}
        self.frames = {}
        self.directory = None
        self.server = None
        self.thread = None
        self.stopping = threading.Event()
        self.capture = capture or self._capture
        self.monitors = monitors
        self.enabled = enabled
        self.runtime = runtime
        self.timeout = timeout

    def _capture(self, name):
        try:
            result = subprocess.run(['grim', '-l', '1', '-o', name, '-'], check=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=self.timeout)
        except (OSError, subprocess.SubprocessError) as error:
            raise ValueError('Desktop capture is unavailable. The display must be awake and unlocked.') from error
        return result.stdout

    def __enter__(self):
        if not self.enabled:
            return self
        try:
            with ThreadPoolExecutor(max_workers=max(1, min(8, len(self.monitors)))) as executor:
                captures = list(executor.map(lambda monitor: self.capture(monitor['name']), self.monitors))
            for monitor, png in zip(self.monitors, captures):
                if not png.startswith(b'\x89PNG\r\n\x1a\n') or len(png) > MAX_FRAME:
                    raise ValueError('Desktop capture did not produce a supported PNG frame.')
                token = secrets.token_urlsafe(24)
                self.tokens[monitor['name']] = token
                self.frames[token] = png
            self.directory = tempfile.TemporaryDirectory(prefix='after-dark-', dir=self.runtime or os.environ['XDG_RUNTIME_DIR'])
            os.chmod(self.directory.name, 0o700)
            self.path = str(Path(self.directory.name) / 'frame.sock')
            self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.server.bind(self.path)
            os.chmod(self.path, 0o600)
            self.server.listen(8)
            self.server.settimeout(0.1)
            self.thread = threading.Thread(target=self._serve, daemon=True)
            self.thread.start()
            return self
        except Exception:
            self.__exit__(None, None, None)
            raise

    def arguments(self, name):
        return ['--desktop-socket', self.path, '--desktop-token', self.tokens[name]] if name in self.tokens else []

    def _serve(self):
        while not self.stopping.is_set():
            try:
                connection, _ = self.server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with connection:
                connection.settimeout(2)
                try:
                    request = b''
                    while b'\n' not in request and len(request) < 128:
                        part = connection.recv(128 - len(request))
                        if not part:
                            break
                        request += part
                    token = request.strip().decode('ascii')
                    frame = self.frames.pop(token, b'')
                    connection.sendall(struct.pack('!I', len(frame)) + frame)
                except (OSError, UnicodeError):
                    continue

    def __exit__(self, *_):
        self.stopping.set()
        if self.server:
            self.server.close()
        if self.thread:
            self.thread.join(timeout=3)
        self.frames.clear()
        self.tokens.clear()
        if self.directory:
            self.directory.cleanup()
