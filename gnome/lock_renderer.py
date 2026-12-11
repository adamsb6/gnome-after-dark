#!/usr/bin/env python3
"""Render bundled animations in a private compositor, never on the user's desktop.

Only PNG frames cross into Shell. No desktop screenshots, keyboard events,
passwords, authentication calls or window actors cross this boundary.
"""
import argparse
import os
from pathlib import Path
import random
import signal
import subprocess
import sys
import time


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--width', type=int, default=960)
    parser.add_argument('--height', type=int, default=540)
    parser.add_argument('--scale', type=float, default=1)
    parser.add_argument('--worker', action='store_true')
    return parser.parse_args()


def supervise(args):
    # A dedicated runtime directory also isolates compositor/portal sockets.
    import tempfile
    with tempfile.TemporaryDirectory(prefix='after-dark-lock-') as runtime:
        os.chmod(runtime, 0o700)
        env = dict(os.environ, XDG_RUNTIME_DIR=runtime, GDK_BACKEND='wayland',
                   GSK_RENDERER='cairo', LIBGL_ALWAYS_SOFTWARE='1', GTK_A11Y='none')
        for key in ('DISPLAY', 'WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS', 'SESSION_MANAGER'):
            env.pop(key, None)
        command = ['dbus-run-session', '--', 'mutter', '--headless', '--no-x11',
                   f'--virtual-monitor={args.width}x{args.height}',
                   '--wayland-display=after-dark-lock', '--', sys.executable,
                   str(Path(__file__).resolve()), '--worker', '--output', str(args.output),
                   '--width', str(args.width), '--height', str(args.height), '--scale', str(args.scale)]
        if args.config:
            command += ['--config', str(args.config)]
        child = subprocess.Popen(command, env=env, start_new_session=True,
                                 stdout=subprocess.DEVNULL, stderr=sys.stderr)
        def stop(*_):
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        try:
            return child.wait()
        finally:
            stop()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()


def worker(args):
    from core import Settings
    from app import Browser, Gtk, GLib, WebKit
    settings = Settings(args.config)
    if not settings.data['showOnLock']:
        return 0
    Gtk.init()
    browser = Browser()
    module = settings.data['selected']
    if settings.data['shuffle']:
        module = random.choice(list(settings.modules))
    view = browser.view(settings.modules[module], dict(settings.data, muted=True), audio=False)
    view.set_zoom_level(args.scale)
    window = Gtk.Window(default_width=args.width, default_height=args.height, decorated=False)
    window.set_child(view)
    window.present()
    loop = GLib.MainLoop()
    busy = False
    frames = 0
    args.output.mkdir(mode=0o700, parents=True, exist_ok=True)
    def captured(web, result):
        nonlocal busy, frames
        try:
            texture = web.get_snapshot_finish(result)
            temporary = args.output / '.frame.png'
            texture.save_to_png(str(temporary))
            os.replace(temporary, args.output / 'frame.png')
            frames += 1
        except GLib.Error as error:
            print(error, file=sys.stderr)
            loop.quit()
        finally:
            busy = False
    started = time.monotonic()
    def tick():
        nonlocal busy
        # Shell refreshes this lease; a crash/disconnected consumer stops the worker.
        lease = args.output / 'lease'
        if time.monotonic() - started > 10 and (not lease.exists() or time.time() - lease.stat().st_mtime > 10):
            loop.quit()
            return False
        if not busy and not view.is_loading():
            busy = True
            view.get_snapshot(WebKit.SnapshotRegion.VISIBLE, WebKit.SnapshotOptions.NONE, None, captured)
        return True
    GLib.timeout_add(100, tick)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: (loop.quit(), False)[1])
    view.connect('web-process-terminated', lambda *_: loop.quit())
    view.connect('load-failed', lambda *_: (loop.quit(), False)[1])
    loop.run()
    window.destroy()
    return 0 if frames else 1


if __name__ == '__main__':
    options = arguments()
    options.output = options.output.resolve()
    if not 1 <= options.scale <= 4:
        sys.exit('Invalid monitor scale')
    if not 160 <= options.width <= 16384 or not 90 <= options.height <= 16384 or options.width * options.height > 33554432:
        sys.exit('Invalid frame dimensions')
    sys.exit(worker(options) if options.worker else supervise(options))
