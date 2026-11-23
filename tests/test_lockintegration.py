import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from lockintegration import patched_lock

SOURCE = '''Item {
  property bool previewVisible: false
  function beginLock() {
    resetAuthenticationState()
    lockRequested = true
    armBlankTimer()
    queueSessionLock()
  }
  function finishUnlock() {
    lockRequested = false
    pendingSessionLock = false
    sessionLock.locked = false
  }
  function requestSessionLock() { sessionLock.locked = true }
  WlSessionLockSurface {
      LockView {
        inputEnabled: root.lockRequested
        onSubmitPassword: function(password) { root.submitPassword(password) }
        onWakeRequested: root.runWake()
      }
  }
  Timer { onTriggered: { if (root.lockRequested && !root.authenticatingPassword) root.runBlank() } }
  PanelWindow {
    MouseArea {
      onClicked: root.previewVisible = false
    }
  }
  ShellIpc {
    function preview() {
      root.previewVisible = true
    }
  }
  PamContext { config: "omarchy-lock-password" }
}'''


class LockIntegrationTests(unittest.TestCase):
    def test_preserves_session_lock_and_authentication(self):
        result = patched_lock(SOURCE, '/usr/share/omarchy-after-dark')
        self.assertIn('sessionLock.locked = true', result)
        self.assertIn('sessionLock.locked = false', result)
        self.assertIn('queueSessionLock()', result)
        self.assertIn('onSubmitPassword: function(password) { root.submitPassword(password) }', result)
        self.assertIn('PamContext { config: "omarchy-lock-password" }', result)
        self.assertIn('inputEnabled: root.lockRequested && !root.afterDarkShowing', result)
        self.assertIn('onDismissed: root.dismissAfterDark()', result)
        self.assertNotIn('import QtWebEngine', result)

    def test_unknown_lock_implementation_is_refused(self):
        with self.assertRaises(ValueError):
            patched_lock(SOURCE.replace('inputEnabled: root.lockRequested', 'inputEnabled: somethingElse'), '/assets')
