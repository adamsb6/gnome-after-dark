import QtQuick
import Quickshell.Io

// This item is inside Omarchy's existing WlSessionLockSurface. The browser
// stays in an external renderer and never receives password or input events.
FocusScope {
    id: root
    property var session: ({ready: false})
    property string outputName: ""
    property string frame: ""
    property bool armed: false
    property point lastPointer: Qt.point(-1, -1)
    signal dismissed()
    focus: visible
    function arguments() {
        const args = ["omarchy-after-dark", "render-lock", "--width", String(Math.round(width)), "--height", String(Math.round(height))]
        if (session.module) args.push("--module", session.module)
        if (session.audioOwner === outputName) args.push("--audio-owner")
        if (session.socket && session.frames && session.frames[outputName])
            args.push("--desktop-socket", session.socket, "--desktop-token", session.frames[outputName])
        return args
    }
    onVisibleChanged: {
        armed = false; lastPointer = Qt.point(-1, -1)
        if (visible) Qt.callLater(forceActiveFocus)
        else frame = ""
    }
    Timer { interval: 650; running: root.visible; onTriggered: root.armed = true }
    Rectangle { anchors.fill: parent; color: "black" }
    Image { anchors.fill: parent; source: root.frame; cache: false; asynchronous: true; fillMode: Image.Stretch }
    Process {
        id: renderer
        command: root.arguments()
        running: root.visible && root.session.ready === true && root.width > 0 && root.height > 0
        stdout: SplitParser {
            onRead: function(line) {
                if (line.length <= 4 * 1024 * 1024 && line.startsWith("data:image/jpeg;base64,")) root.frame = line
            }
        }
        onExited: function(code) { if (root.visible) root.dismissed() }
    }
    MouseArea {
        anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons
        onPressed: if (root.armed) root.dismissed()
        onPositionChanged: function(mouse) {
            const previous = root.lastPointer
            root.lastPointer = Qt.point(mouse.x, mouse.y)
            if (root.armed && previous.x >= 0 && Math.abs(previous.x - mouse.x) + Math.abs(previous.y - mouse.y) > 8) root.dismissed()
        }
        onWheel: function(wheel) { wheel.accepted = true; if (root.armed) root.dismissed() }
    }
    Keys.onPressed: function(event) { event.accepted = true; if (root.armed) root.dismissed() }
}
