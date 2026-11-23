import QtQuick
import QtQuick.Controls

ListView {
    id: view
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    flickableDirection: Flickable.VerticalFlick
    maximumFlickVelocity: 6500
    flickDeceleration: 2200
    reuseItems: true
    property real wheelRowHeight: 54
    function bounded(y) { return Math.max(originY, Math.min(originY + Math.max(0, contentHeight - height), y)) }
    ScrollBar.vertical: ScrollBar {
        policy: ScrollBar.AlwaysOn
        minimumSize: 0.08
        width: 14
    }
    NumberAnimation { id: wheelMotion; target: view; property: "contentY"; duration: 130; easing.type: Easing.OutCubic }
    WheelHandler {
        target: null
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: function(event) {
            if (event.pixelDelta.y !== 0) {
                wheelMotion.stop()
                view.contentY = view.bounded(view.contentY - event.pixelDelta.y)
            } else if (event.angleDelta.y !== 0) {
                const start = wheelMotion.running ? wheelMotion.to : view.contentY
                const destination = view.bounded(start - event.angleDelta.y / 120 * view.wheelRowHeight * 3)
                wheelMotion.stop()
                wheelMotion.from = view.contentY
                wheelMotion.to = destination
                wheelMotion.start()
            }
            event.accepted = true
        }
    }
    onDraggingChanged: if (dragging) wheelMotion.stop()
}
