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
  property int blankFrames: 0
  property bool decodedInBackground: false
  Item { id: anchor; width: 20; height: 20 }
  QuickPanel { id: quick; anchorItem: anchor; bar: null; Component.onCompleted: { refresh(); open() } }
  Window {
    id: stage
    // A lock surface may still have provisional geometry when preparation ends.
    visible: true; width: 640; height: 480
    LockedSaver {
      id: saver; anchors.fill: parent; outputName: "test"
      session: ({ready: true, module: "starry-night", frames: {}, outputs: {test: {width: 1800, height: 1200, scale: 1.6}}})
    }
  }
  Timer { interval: 1; repeat: true; running: true; onTriggered: {
    if (saver.displayedFrames > 0 && !saver.displayedFrameReady) blankFrames++
    if (saver.displayedFrames > 0 && saver.decoding) decodedInBackground = true
  } }
  Timer { interval: 1500; running: true; onTriggered: quick.choose("puzzle") }
  Timer { interval: 1800; running: true; onTriggered: { stage.width = 1800; stage.height = 1200 } }
  Timer { interval: 5000; running: true; onTriggered: {
    console.log("after-dark-frame=" + (saver.frame.length > 20))
    console.log("after-dark-picker=" + (quick.selected === "puzzle" && quick.options.length > 90))
    console.log("after-dark-buffering=" + (blankFrames === 0 && decodedInBackground && saver.displayedFrames > 15))
    console.log("after-dark-frames=" + saver.displayedFrames)
    console.log("after-dark-native-pixels=" + (saver.framePixelSize.width === 2880 && saver.framePixelSize.height === 1920 && saver.width === 1800 && saver.height === 1200))
    Qt.quit()
  } }
}
''')
    env = dict(os.environ, QT_QPA_PLATFORM='wayland', QT_QPA_PLATFORMTHEME='generic', QT_QUICK_BACKEND='software', XDG_CONFIG_HOME=str(config / 'settings'),
               PATH=str(root / 'build') + ':' + os.environ['PATH'])
    result = subprocess.run(['quickshell', '-p', str(config / 'shell.qml')], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
    assert result.returncode == 0 and all(value in result.stdout for value in ['after-dark-frame=true', 'after-dark-picker=true', 'after-dark-buffering=true', 'after-dark-native-pixels=true']), result.stdout[-5000:]
    print('ok — locked playback retains native monitor pixels through late surface sizing, without blanking decoded frames')
