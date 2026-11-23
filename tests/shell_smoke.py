"""Load the real shell components in a disposable config, without taking a lock."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
shell = Path(os.environ.get('OMARCHY_PATH', '/usr/share/omarchy')) / 'shell'
if not shell.exists():
    raise SystemExit('This integration check requires an installed Omarchy shell.')
with tempfile.TemporaryDirectory(prefix='after-dark-shell-test-') as directory:
    config = Path(directory)
    for name in ['Commons', 'Ui', 'services']:
        shutil.copytree(shell / name, config / name)
    for name in ['QuickPanel.qml', 'desktop/LockedSaver.qml']:
        shutil.copyfile(root / name, config / Path(name).name)
    shutil.copytree(root / 'i18n', config / 'i18n')
    (config / 'shell.qml').write_text('''
import QtQuick
import QtQuick.Window
import Quickshell
ShellRoot {
  Item { id: anchor; width: 20; height: 20 }
  QuickPanel { id: quick; anchorItem: anchor; bar: null; Component.onCompleted: { refresh(); open() } }
  Window {
    visible: true; width: 640; height: 480
    LockedSaver { id: saver; anchors.fill: parent; session: ({ready: true, module: "puzzle", frames: {}}) }
  }
  Timer { interval: 1500; running: true; onTriggered: quick.choose("puzzle") }
  Timer { interval: 3500; running: true; onTriggered: {
    console.log("after-dark-frame=" + (saver.frame.length > 20))
    console.log("after-dark-picker=" + (quick.selected === "puzzle" && quick.options.length > 90))
    Qt.quit()
  } }
}
''')
    env = dict(os.environ, QT_QPA_PLATFORM='wayland', QT_QPA_PLATFORMTHEME='generic', QT_QUICK_BACKEND='software', XDG_CONFIG_HOME=str(config / 'settings'),
               PATH=str(root / 'build') + ':' + os.environ['PATH'])
    result = subprocess.run(['quickshell', '-p', str(config / 'shell.qml')], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
    assert result.returncode == 0 and 'after-dark-frame=true' in result.stdout and 'after-dark-picker=true' in result.stdout, result.stdout[-5000:]
    print('ok — native bar panel loads and locked-surface component receives isolated renderer frames')
