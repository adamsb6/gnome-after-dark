import QtQuick
import Quickshell
import qs.Ui as Ui

Ui.BarWidget {
    id: root
    moduleName: "io.github.adamsb6.after-dark"
    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight
    Ui.BarIconButton {
        id: button
        anchors.fill: parent
        bar: root.bar
        text: "󰖔"
        tooltipText: "After Dark"
        onPressed: function(mouseButton) {
            Quickshell.execDetached(["omarchy-after-dark", mouseButton === Qt.RightButton ? "launch" : "open",
                mouseButton === Qt.RightButton ? "--force" : "--from-bar"])
        }
    }
}
