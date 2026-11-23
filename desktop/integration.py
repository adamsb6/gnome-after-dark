#!/usr/bin/env python3
"""Build a user-owned idle clone from the installed Omarchy version, changing only its launcher."""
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

PLUGIN_ID = 'io.github.adamsb6.after-dark-idle'
SOURCE_ID = 'omarchy.idle'


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout.strip()


def patched_service(source):
    old = '|| omarchy-launch-screensaver"'
    if source.count(old) != 1:
        raise ValueError('This Omarchy idle service has changed. No files were modified; update After Dark integration support.')
    return source.replace(old, '|| omarchy-after-dark launch"')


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
        print(json.dumps({'ok': True, 'enabled': True}))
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['enable', 'disable', 'status'])
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        if args.action == 'enable':
            enable()
        else:
            plugins = json.loads(run('omarchy', 'plugin', 'list', '--json'))
            installed = next((p for p in plugins if p['id'] == PLUGIN_ID), None)
            if args.action == 'disable' and installed:
                run('omarchy', 'plugin', 'disable', PLUGIN_ID)
            print(json.dumps({'ok': True, 'enabled': bool(installed and installed.get('enabled')) if args.action == 'status' else False}))
    except (OSError, ValueError, KeyError, StopIteration, subprocess.CalledProcessError) as error:
        detail = error.stderr.strip() if isinstance(error, subprocess.CalledProcessError) else str(error)
        print(detail or 'Could not locate the installed Omarchy idle plugin.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
