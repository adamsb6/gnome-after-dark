#!/usr/bin/env python3
"""Build a user-owned idle clone with the After Dark launcher and live timeout handling."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import fcntl

PLUGIN_ID = 'io.github.adamsb6.after-dark-idle'
SOURCE_ID = 'omarchy.idle'

MONITOR = '''  IdleMonitor {
    id: idleMonitor
    enabled: root.idleEnabled && root.idleTimersEnabled
    timeout: Math.max(1, root.firstIdleTimeoutSeconds)
    respectInhibitors: true
    onIsIdleChanged: root.handleIdleChanged()
  }'''

RELOADABLE_MONITOR = '''  Component {
    id: afterDarkIdleMonitor
    IdleMonitor {
      enabled: root.idleEnabled && root.idleTimersEnabled
      timeout: Math.max(1, root.firstIdleTimeoutSeconds)
      respectInhibitors: true
    }
  }
  Loader {
    id: idleMonitor
    active: root.idleEnabled && root.idleTimersEnabled
    sourceComponent: afterDarkIdleMonitor
    readonly property bool isIdle: item ? item.isIdle : false
    onIsIdleChanged: root.handleIdleChanged()
  }
  Connections {
    target: root
    function onFirstIdleTimeoutSecondsChanged() {
      // Recreate the monitor: this Quickshell version receives the new Wayland
      // notification but loses its isIdle callback when timeout is mutated.
      idleMonitor.sourceComponent = null
      idleMonitor.sourceComponent = afterDarkIdleMonitor
    }
  }'''


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout.strip()


def patched_service(source):
    old = '|| omarchy-launch-screensaver"'
    if source.count(old) != 1 or source.count(MONITOR) != 1:
        raise ValueError('This Omarchy idle service has changed. No files were modified; update After Dark integration support.')
    return source.replace(old, '|| omarchy-after-dark launch --idle"').replace(MONITOR, RELOADABLE_MONITOR)


def enable():
    catalog = json.loads(run('omarchy', 'plugin', 'catalog'))
    original = next(p for p in catalog if p['id'] == SOURCE_ID and p.get('firstParty'))
    # Never switch another custom idle implementation out from under its owner.
    installed = json.loads(run('omarchy', 'plugin', 'list', '--json'))
    for plugin in installed:
        if plugin.get('clonedFrom') == SOURCE_ID and plugin['id'] != PLUGIN_ID and plugin.get('enabled'):
            raise ValueError('Another custom idle plugin is enabled. Restore Omarchy idle before enabling After Dark.')
    source = Path(original['sourceDir'])
    service = (source / 'Service.qml').read_text()
    patched = patched_service(service)
    plugins = Path.home() / '.config/omarchy/plugins'
    plugins.mkdir(parents=True, exist_ok=True)
    target = plugins / PLUGIN_ID
    if target.is_symlink():
        raise ValueError('The After Dark idle integration path is a symlink; refusing to replace it.')
    if target.exists():
        existing = json.loads((target / 'manifest.json').read_text())
        if existing.get('id') != PLUGIN_ID or not existing.get('afterDarkManaged'):
            raise ValueError('The idle integration folder contains unmanaged files.')
    stage = Path(tempfile.mkdtemp(prefix='.after-dark-', dir=plugins))
    backup = None
    try:
        shutil.copytree(source, stage, dirs_exist_ok=True)
        (stage / 'Service.qml').write_text(patched)
        manifest = json.loads((stage / 'manifest.json').read_text())
        manifest.update(id=PLUGIN_ID, name='After Dark idle', author='Brandon Adams', afterDarkManaged=True,
                        omarchy={'clonedFrom': SOURCE_ID},
                        sourceDigest=hashlib.sha256(service.encode()).hexdigest())
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        run('omarchy', 'plugin', 'validate', str(stage))
        if target.exists():
            backup = Path(tempfile.mkdtemp(prefix='.after-dark-backup-', dir=plugins))
            backup.rmdir()
            target.rename(backup)
        stage.rename(target)
        run('omarchy-shell', 'shell', 'rescanPlugins')
        for attempt in range(40):
            known = json.loads(run('omarchy', 'plugin', 'list', '--json'))
            if any(p['id'] == PLUGIN_ID for p in known):
                break
            time.sleep(0.05)
        else:
            raise ValueError('The shell did not discover the idle integration.')
        run('omarchy', 'plugin', 'enable', PLUGIN_ID)
        if backup:
            shutil.rmtree(backup)
    except Exception:
        if backup and backup.exists():
            if target.exists():
                shutil.rmtree(target)
            backup.rename(target)
            subprocess.run(['omarchy-shell', 'shell', 'rescanPlugins'], capture_output=True)
        elif target.exists() and not stage.exists():
            shutil.rmtree(target)
            subprocess.run(['omarchy-shell', 'shell', 'rescanPlugins'], capture_output=True)
        raise
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def read_timeout(path=None):
    path = path or Path.home() / '.config/omarchy/shell.json'
    config = json.loads(path.read_text()) if path.exists() else {}
    value = config.get('idle', {}).get('screensaver', 150)
    if value is False or value == 'never':
        return 0
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError('The Omarchy screensaver timeout is not a valid number of seconds.')
    return int(value)


def set_timeout(seconds, path=None):
    if isinstance(seconds, bool) or not isinstance(seconds, int) or not 0 <= seconds <= 86400:
        raise ValueError('The idle timeout must be between 0 and 86400 seconds.')
    path = path or Path.home() / '.config/omarchy/shell.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    with (path.parent / '.after-dark-settings.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for attempt in range(5):
            before = path.read_bytes() if path.exists() else b'{}'
            config = json.loads(before)
            if not isinstance(config, dict) or not isinstance(config.get('idle', {}), dict):
                raise ValueError('Invalid Omarchy shell configuration; no settings were changed.')
            config.setdefault('idle', {})['screensaver'] = seconds
            fd, name = tempfile.mkstemp(prefix='.after-dark-', dir=path.parent)
            try:
                if path.exists():
                    os.fchmod(fd, path.stat().st_mode & 0o777)
                with os.fdopen(fd, 'w') as file:
                    json.dump(config, file, indent=2)
                    file.write('\n')
                    file.flush()
                    os.fsync(file.fileno())
                if (path.read_bytes() if path.exists() else b'{}') != before:
                    continue
                os.replace(name, path)
                return
            finally:
                if os.path.exists(name):
                    os.unlink(name)
        raise ValueError('Omarchy settings are changing. Try setting the timeout again.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['enable', 'disable', 'status', 'timeout', 'lock-enable', 'lock-disable'])
    parser.add_argument('--seconds', type=int)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        from lockintegration import LOCK_ID, enable_lock
        if args.action == 'enable':
            enable()
        elif args.action == 'lock-enable':
            enable_lock(run, Path(__file__).resolve().parents[1])
        elif args.action == 'timeout':
            set_timeout(args.seconds)
        plugins = json.loads(run('omarchy', 'plugin', 'list', '--json'))
        installed = next((p for p in plugins if p['id'] == PLUGIN_ID), None)
        lock_plugin = next((p for p in plugins if p['id'] == LOCK_ID), None)
        if args.action == 'disable' and installed:
            run('omarchy', 'plugin', 'disable', PLUGIN_ID)
        if args.action == 'lock-disable' and lock_plugin:
            if run('omarchy-shell', 'lock', 'isLocked') == 'true':
                raise ValueError('Unlock the session before changing the lock screensaver integration.')
            run('omarchy', 'plugin', 'disable', LOCK_ID)
        print(json.dumps({'ok': True, 'enabled': bool(installed and installed.get('enabled')) if args.action != 'disable' else False,
                          'lockEnabled': bool(lock_plugin and lock_plugin.get('enabled')) if args.action != 'lock-disable' else False,
                          'timeout': read_timeout()}))
    except (OSError, ValueError, KeyError, StopIteration, subprocess.CalledProcessError) as error:
        detail = error.stderr.strip() if isinstance(error, subprocess.CalledProcessError) else str(error)
        print(detail or 'Could not locate the installed Omarchy idle plugin.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
