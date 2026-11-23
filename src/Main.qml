import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts
import QtWebEngine

ApplicationWindow {
    id: win
    width: 1120; height: 790
    minimumWidth: 850; minimumHeight: 640
    visible: true
    title: qsTr("After Dark") + (backend.dirty ? " *" : "")
    color: "#101114"
    Material.theme: Material.Dark
    Material.accent: theme.accent
    Material.roundedScale: theme.radius
    property bool closingApproved: false
    property bool helpVisible: false
    property bool editingText: activeFocusItem !== null && (activeFocusItem instanceof TextInput || activeFocusItem instanceof TextEdit)
    property var visibleModules: backend.modules.filter(m =>
        (showCss.checked || m.kind !== "css") && (m.name + " " + m.edition).toLowerCase().includes(search.text.toLowerCase()))
    onClosing: function(event) {
        if (backend.dirty && !closingApproved) { event.accepted = false; discard.open() }
    }
    Shortcut { sequence: "Ctrl+S"; context: Qt.ApplicationShortcut; onActivated: { win.contentItem.forceActiveFocus(); backend.save() } }
    Shortcut { sequence: "Ctrl+Z"; context: Qt.ApplicationShortcut; onActivated: backend.revert() }
    Shortcut { sequence: "Ctrl+P"; context: Qt.ApplicationShortcut; onActivated: backend.preview() }
    Shortcut { sequence: "?"; enabled: !win.editingText; context: Qt.ApplicationShortcut; onActivated: win.helpVisible = !win.helpVisible }
    Shortcut { sequence: "Q"; enabled: !win.editingText; context: Qt.ApplicationShortcut; onActivated: win.close() }
    Item {
        anchors.fill: parent
        LayoutMirroring.enabled: translator.language !== "" && Qt.locale().textDirection === Qt.RightToLeft
        LayoutMirroring.childrenInherit: true
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 24; spacing: 12
            RowLayout {
                ColumnLayout {
                    spacing: 3
                    Label { text: "AFTER DARK"; font.pixelSize: 26; font.bold: true; font.letterSpacing: 3 }
                    Label { text: qsTr("The classics, after hours."); color: "#a4a6ae" }
                }
                Item { Layout.fillWidth: true }
                Button { text: qsTr("Use on idle"); enabled: !backend.integrationBusy; onClicked: backend.integration("enable") }
                Button { text: qsTr("Restore Omarchy"); enabled: !backend.integrationBusy; onClicked: backend.integration("disable") }
            }
            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 24
                ColumnLayout {
                    Layout.preferredWidth: 280; Layout.fillHeight: true
                    TextField { id: search; objectName: "module-search"; Layout.fillWidth: true; placeholderText: qsTr("Find a screensaver"); selectByMouse: true }
                    CheckBox { id: showCss; text: qsTr("Include CSS recreations") }
                    Rectangle {
                        color: "#191b20"; radius: theme.radius
                        Layout.fillWidth: true; Layout.fillHeight: true
                        ListView {
                            id: list; objectName: "module-list"; anchors.fill: parent; anchors.margins: 5
                            clip: true; model: win.visibleModules
                            ScrollBar.vertical: ScrollBar {}
                            delegate: ItemDelegate {
                                required property var modelData
                                width: ListView.view.width
                                highlighted: backend.selected === modelData.id
                                onClicked: backend.selected = modelData.id
                                contentItem: Column {
                                    spacing: 3
                                    Label { width: parent.width; text: modelData.name; textFormat: Text.PlainText; elide: Text.ElideRight }
                                    Label { width: parent.width; text: modelData.edition; textFormat: Text.PlainText; font.pixelSize: 10; color: "#9a9da6"; elide: Text.ElideRight }
                                }
                            }
                        }
                    }
                    Label { text: qsTr("%1 screensavers").arg(win.visibleModules.length.toLocaleString(Qt.locale(), 'f', 0)); color: "#9a9da6" }
                }
                ColumnLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10
                    RowLayout {
                        Label { text: backend.moduleName; textFormat: Text.PlainText; font.pixelSize: 22; font.bold: true; Layout.fillWidth: true }
                        Button { text: qsTr("Preview fullscreen"); onClicked: backend.preview() }
                    }
                    Rectangle {
                        Layout.fillWidth: true; Layout.preferredHeight: Math.min(260, win.height * 0.32)
                        color: "#070709"; border.color: "#34373e"; border.width: 8; radius: theme.radius
                        WebEngineView {
                            id: preview
                            objectName: "module-preview"
                            anchors.fill: parent; anchors.margins: 9
                            url: backend.previewUrl
                            backgroundColor: "black"
                            settings.playbackRequiresUserGesture: true
                            settings.localStorageEnabled: false
                            settings.fullScreenSupportEnabled: false
                            userScripts.collection: [{
                                name: "after-dark-host", injectionPoint: WebEngineScript.DocumentCreation,
                                worldId: WebEngineScript.MainWorld, sourceCode: backend.hostScript
                            }]
                            onContextMenuRequested: function(request) { request.accepted = true }
                            onLoadingChanged: function(request) {
                                if (request.status === WebEngineView.LoadFailedStatus) loadError.visible = true
                                else if (request.status === WebEngineView.LoadSucceededStatus) loadError.visible = false
                            }
                        }
                        Label { id: loadError; anchors.centerIn: parent; visible: false; text: qsTr("The preview could not load."); color: "#ffaaaa" }
                    }
                    RowLayout {
                        Label { text: qsTr("Module settings"); font.bold: true; Layout.fillWidth: true }
                        Button { text: qsTr("Restore defaults"); onClicked: backend.resetModule() }
                    }
                    ScrollView {
                        Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                        contentWidth: availableWidth
                        ColumnLayout {
                            width: parent.width; spacing: 8
                            Repeater {
                                model: backend.fields
                                delegate: RowLayout {
                                    id: fieldRow
                                    required property var modelData
                                    Layout.fillWidth: true
                                    Label { text: fieldRow.modelData.label; textFormat: Text.PlainText; Layout.preferredWidth: 180; wrapMode: Text.WordWrap }
                                    CheckBox {
                                        visible: fieldRow.modelData.type === "boolean"
                                        checked: backend.value(fieldRow.modelData.name) === "yes"
                                        onToggled: backend.setValue(fieldRow.modelData.name, checked ? "yes" : "no")
                                    }
                                    ComboBox {
                                        objectName: "option-" + fieldRow.modelData.name
                                        visible: fieldRow.modelData.type !== "boolean"; Layout.fillWidth: true
                                        model: fieldRow.modelData.values; editable: fieldRow.modelData.editable
                                        currentIndex: model.indexOf(backend.value(fieldRow.modelData.name))
                                        editText: backend.value(fieldRow.modelData.name)
                                        onActivated: backend.setValue(fieldRow.modelData.name, currentText)
                                        onAccepted: backend.setValue(fieldRow.modelData.name, editText)
                                        onActiveFocusChanged: if (editable && !activeFocus && editText !== backend.value(fieldRow.modelData.name))
                                            backend.setValue(fieldRow.modelData.name, editText)
                                    }
                                }
                            }
                            Label { visible: backend.fields.length === 0; text: qsTr("This module has no settings."); color: "#9a9da6" }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }
            }
            Label { visible: backend.error !== ""; text: backend.error; textFormat: Text.PlainText; color: "#ffaaaa"; wrapMode: Text.Wrap; Layout.fillWidth: true }
            Label { visible: backend.notice !== ""; text: backend.notice; textFormat: Text.PlainText; color: "#adcf9f"; wrapMode: Text.Wrap; Layout.fillWidth: true }
            Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: "#30323a" }
            RowLayout {
                CheckBox { text: qsTr("Shuffle on each start"); checked: backend.shuffle; onToggled: backend.shuffle = checked }
                CheckBox { text: qsTr("All monitors"); checked: backend.allMonitors; onToggled: backend.allMonitors = checked }
                Item { Layout.fillWidth: true }
                Button { text: qsTr("Revert"); enabled: backend.dirty; onClicked: backend.revert() }
                Button { objectName: "apply"; text: qsTr("Apply"); highlighted: true; enabled: backend.dirty; onClicked: backend.save() }
            }
            Label { text: "After Dark © 1989–1998 Berkeley Systems · Browser preservation by Vortitron / Bryan Braun"; color: "#747780"; font.pixelSize: 10 }
        }
    }
    Dialog {
        id: discard; anchors.centerIn: parent; modal: true
        title: qsTr("Discard unsaved changes?")
        standardButtons: Dialog.Discard | Dialog.Cancel
        onDiscarded: { win.closingApproved = true; win.close() }
    }
    Dialog {
        anchors.centerIn: parent; visible: win.helpVisible; modal: true
        title: qsTr("Keyboard shortcuts")
        Label { text: qsTr("Ctrl+S  Apply\nCtrl+Z  Revert unsaved changes\nCtrl+P  Fullscreen preview\nQ  Quit\n?  Show shortcuts") }
        standardButtons: Dialog.Close
        onRejected: win.helpVisible = false
    }
}
