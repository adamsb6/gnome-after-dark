"""Manual Wayland check: leave input idle for eight seconds. No lock or config changes."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'desktop'))
from integration import RELOADABLE_MONITOR

source='''import QtQuick
import Quickshell
import Quickshell.Wayland
ShellRoot {
 id: root
 property bool idleEnabled: true
 property bool idleTimersEnabled: true
 property int firstIdleTimeoutSeconds: 300
 function handleIdleChanged() {}
'''+RELOADABLE_MONITOR+'''
 Timer { interval: 1000; running: true; onTriggered: root.firstIdleTimeoutSeconds=3 }
 Timer { interval: 8000; running: true; onTriggered: {console.log('changed-timeout-fired='+idleMonitor.isIdle);Qt.quit()} }
}'''
with tempfile.TemporaryDirectory(prefix='after-dark-idle-') as directory:
    file=Path(directory)/'shell.qml';file.write_text(source)
    result=subprocess.run(['quickshell','-p',str(file)],capture_output=True,text=True,timeout=15,
                          env=dict(os.environ,QT_QPA_PLATFORM='wayland'))
    assert result.returncode==0 and 'changed-timeout-fired=true' in result.stdout+result.stderr, result.stdout+result.stderr
    print('ok — changing the idle timeout produces a fresh, working Wayland notification')
