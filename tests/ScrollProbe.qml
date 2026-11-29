import QtQuick
import "../src" as App
Window {
    width: 400; height: 500; visible: true
    App.SmoothList {
        anchors.fill: parent; objectName: "scroll-probe"
        model: 127
        delegate: Rectangle { width: 380; height: 54; color: index%2 ? "#444" : "#222" }
    }
}
