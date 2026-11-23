"""Add a visual overlay to a user-owned clone while preserving Omarchy authentication."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import time

LOCK_ID = 'io.github.adamsb6.after-dark-lock'


def patched_lock(source, assets):
    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError('This Omarchy lock service has changed. The lock integration was not modified.')
        source = source.replace(old, new)
    replace('  property bool previewVisible: false', '''  property bool previewVisible: false
  property bool afterDarkShowing: false
  property var afterDarkSession: ({ready: false, frames: {}})
  function startAfterDark() {
    afterDarkSession = ({ready: false, frames: {}})
    afterDarkShowing = true
  }
  function dismissAfterDark() {
    afterDarkShowing = false
    afterDarkSession = ({ready: false, frames: {}})
    if (previewVisible) previewVisible = false
    runWake()
  }''')
    replace('    lockRequested = true\n    armBlankTimer()', '    lockRequested = true\n    startAfterDark()\n    armBlankTimer()')
    replace('    lockRequested = false\n    pendingSessionLock = false', '    afterDarkShowing = false\n    lockRequested = false\n    pendingSessionLock = false')
    replace('        inputEnabled: root.lockRequested', '        inputEnabled: root.lockRequested && !root.afterDarkShowing')
    replace('if (root.lockRequested && !root.authenticatingPassword) root.runBlank()',
            'if (root.lockRequested && !root.authenticatingPassword && !root.afterDarkShowing) root.runBlank()')
    replace('        onWakeRequested: root.runWake()\n      }', '''        onWakeRequested: root.runWake()
      }
      LockedSaver {
        anchors.fill: parent
        visible: root.afterDarkShowing
        session: root.afterDarkSession
        outputName: lockSurface.screen ? lockSurface.screen.name : ""
        onDismissed: root.dismissAfterDark()
      }''')
    replace('      onClicked: root.previewVisible = false\n    }', '''      onClicked: root.previewVisible = false
    }
    onVisibleChanged: if (!visible && root.afterDarkShowing && !root.currentlyLocked()) root.dismissAfterDark()
    LockedSaver {
      anchors.fill: parent
      visible: root.previewVisible && root.afterDarkShowing
      session: root.afterDarkSession
      outputName: previewWindow.screen ? previewWindow.screen.name : ""
      onDismissed: root.dismissAfterDark()
    }''')
    replace('      root.previewVisible = true', '      root.startAfterDark()\n      root.previewVisible = true')
    command = json.dumps(['python3', str(Path(assets) / 'desktop/lock_prepare.py'), '--assets', str(assets)])
    extra = '''
  Process {
    id: afterDarkPrepare
    command: COMMAND
    running: root.afterDarkShowing
    stdout: SplitParser {
      onRead: function(line) {
        try {
          if (line.length > 65536) return
          const value = JSON.parse(line)
          if (value.ready === true) root.afterDarkSession = value
        } catch (_) {}
      }
    }
    onExited: if (root.afterDarkShowing && !root.afterDarkSession.ready) root.afterDarkSession = ({ready: true, frames: {}})
  }
'''.replace('COMMAND', command)
    index = source.rfind('}')
    return source[:index] + extra + source[index:]


def enable_lock(run, assets):
    if run('omarchy-shell', 'lock', 'isLocked') == 'true':
        raise ValueError('Unlock the session before changing the lock screensaver integration.')
    catalog = json.loads(run('omarchy', 'plugin', 'catalog'))
    original = next(p for p in catalog if p['id'] == 'omarchy.lock' and p.get('firstParty'))
    installed = json.loads(run('omarchy', 'plugin', 'list', '--json'))
    if any(p.get('clonedFrom') == 'omarchy.lock' and p['id'] != LOCK_ID and p.get('enabled') for p in installed):
        raise ValueError('Another custom lock plugin is enabled. Restore Omarchy lock before enabling After Dark.')
    source = Path(original['sourceDir'])
    service = (source / 'Service.qml').read_text()
    patched = patched_lock(service, assets)
    plugins = Path.home() / '.config/omarchy/plugins'
    plugins.mkdir(parents=True, exist_ok=True)
    target = plugins / LOCK_ID
    if target.is_symlink() or (target.exists() and not json.loads((target / 'manifest.json').read_text()).get('afterDarkManaged')):
        raise ValueError('The lock integration path contains unmanaged files.')
    stage = Path(tempfile.mkdtemp(prefix='.after-dark-lock-', dir=plugins))
    backup = None
    try:
        shutil.copytree(source, stage, dirs_exist_ok=True)
        (stage / 'Service.qml').write_text(patched)
        shutil.copyfile(Path(assets) / 'desktop/LockedSaver.qml', stage / 'LockedSaver.qml')
        manifest = json.loads((stage / 'manifest.json').read_text())
        metadata = manifest.get('omarchy', {})
        metadata['clonedFrom'] = 'omarchy.lock'
        manifest.update(id=LOCK_ID, name='After Dark lock screensaver', afterDarkManaged=True, omarchy=metadata,
                        sourceDigest=hashlib.sha256(service.encode()).hexdigest())
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        run('omarchy', 'plugin', 'validate', str(stage))
        if target.exists():
            backup = Path(tempfile.mkdtemp(prefix='.after-dark-lock-backup-', dir=plugins)); backup.rmdir(); target.rename(backup)
        stage.rename(target)
        run('omarchy-shell', 'shell', 'rescanPlugins')
        for _ in range(40):
            if any(p['id'] == LOCK_ID for p in json.loads(run('omarchy', 'plugin', 'list', '--json'))):
                break
            time.sleep(0.05)
        else:
            raise ValueError('The shell did not discover the lock integration.')
        run('omarchy', 'plugin', 'enable', LOCK_ID)
        if backup:
            shutil.rmtree(backup)
    except Exception:
        if target.exists() and not stage.exists():
            shutil.rmtree(target)
        if backup and backup.exists():
            backup.rename(target)
        run('omarchy-shell', 'shell', 'rescanPlugins')
        raise
    finally:
        if stage.exists():
            shutil.rmtree(stage)
