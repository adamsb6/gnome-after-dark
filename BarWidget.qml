import QtQuick
import Quickshell
import qs.Ui as Ui

Ui.BarWidget {
    id: root
    moduleName: "io.github.adamsb6.after-dark"
    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight
    readonly property bool opened: panel.opened
    readonly property bool popoutSwitchClosing: panel.popoutSwitchClosing
    function open() { panel.open() }
    function close() { panel.close() }
    function closeForPopoutSwitch() { panel.closeForPopoutSwitch() }
    QuickPanel {
        id: panel
        bar: root.bar
        settings: root.settings
        anchorItem: button
        hostWidget: root
    }
    Ui.BarIconButton {
        id: button
        anchors.fill: parent
        bar: root.bar
        text: "󰖔"
        tooltipText: "After Dark"
        onPressed: function(mouseButton) {
            if (mouseButton === Qt.RightButton) Quickshell.execDetached(["omarchy-after-dark", "launch", "--force"])
            else panel.toggle()
        }
    }
}
