import QtQuick
import QtQuick.Window
import Quickshell.Io

// This item is inside Omarchy's existing WlSessionLockSurface. The browser
// stays in an external renderer and never receives password or input events.
FocusScope {
    id: root
    property var session: ({ready: false})
    property string outputName: ""
    property string frame: ""
    property int front: 0
    property bool decoding: false
    property bool awaitingFrame: false
    property int displayedFrames: 0
    readonly property bool displayedFrameReady: (front === 0 ? firstFrame : secondFrame).status === Image.Ready
    readonly property size framePixelSize: (front === 0 ? firstFrame : secondFrame).sourceSize
    property bool armed: false
    property point lastPointer: Qt.point(-1, -1)
    signal dismissed()
    focus: visible
    function arguments() {
        // A lock surface can acquire its geometry/DPR after the process starts.
        // The prepare step already knows the mode and scale of each output.
        const output = session.outputs && session.outputs[outputName]
        const args = ["omarchy-after-dark", "render-lock", "--width", String(output ? output.width : Math.round(width)),
                      "--height", String(output ? output.height : Math.round(height)),
                      "--scale", String(output ? output.scale : Screen.devicePixelRatio), "--frame-requests"]
        if (session.module) args.push("--module", session.module)
        if (session.audioOwner === outputName) args.push("--audio-owner")
        if (session.socket && session.frames && session.frames[outputName])
            args.push("--desktop-socket", session.socket, "--desktop-token", session.frames[outputName])
        return args
    }
    onVisibleChanged: {
        armed = false; lastPointer = Qt.point(-1, -1)
        if (visible) Qt.callLater(forceActiveFocus)
        else {
            frame = ""; firstFrame.source = ""; secondFrame.source = ""
            decoding = false; awaitingFrame = false
        }
    }
    function decoded(image, index) {
        if (!decoding || index === front) return
        if (image.status === Image.Ready) {
            // Publish only complete images. Keep the previous texture visible
            // throughout asynchronous decoding of the next lossless frame.
            front = index; frame = image.source.toString()
            decoding = false; displayedFrames++
        } else if (image.status === Image.Error) root.dismissed()
    }
    Timer { interval: 650; running: root.visible; onTriggered: root.armed = true }
    Rectangle { anchors.fill: parent; color: "black" }
    Image {
        id: firstFrame
        anchors.fill: parent; visible: root.front === 0
        cache: false; asynchronous: true; fillMode: Image.Stretch
        onStatusChanged: root.decoded(firstFrame, 0)
    }
    Image {
        id: secondFrame
        anchors.fill: parent; visible: root.front === 1
        cache: false; asynchronous: true; fillMode: Image.Stretch
        onStatusChanged: root.decoded(secondFrame, 1)
    }
    Timer {
        interval: 33; repeat: true; running: renderer.running && root.visible
        onTriggered: if (!root.decoding && !root.awaitingFrame) {
            root.awaitingFrame = true
            renderer.write("frame\n")
        }
    }
    Process {
        id: renderer
        command: root.arguments()
        stdinEnabled: true
        onRunningChanged: root.awaitingFrame = false
        running: root.visible && root.session.ready === true && root.width > 0 && root.height > 0
        stdout: SplitParser {
            onRead: function(line) {
                if (line.length <= 192 * 1024 * 1024 && line.startsWith("data:image/png;base64,")) {
                    root.awaitingFrame = false
                    root.decoding = true
                    const back = root.front === 0 ? secondFrame : firstFrame
                    // Identical successive frames need no decode/status change.
                    if (back.source.toString() === line) root.decoding = false
                    else back.source = line
                } else root.dismissed()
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
