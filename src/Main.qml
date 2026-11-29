import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts
import QtWebEngine

ApplicationWindow {
    id: win
    width: 1120; height: 850
    minimumWidth: 850; minimumHeight: 680
    visible: true
    title: qsTr("After Dark") + (backend.dirty ? " *" : "")
    color: theme.background
    font.family: "monospace"
    font.pixelSize: 13
    palette.window: theme.background
    palette.windowText: theme.foreground
    palette.base: theme.background
    palette.alternateBase: theme.surface
    palette.text: theme.foreground
    palette.button: theme.surface
    palette.buttonText: theme.foreground
    palette.highlight: theme.accent
    palette.highlightedText: theme.accentForeground
    palette.placeholderText: theme.secondary
    Material.theme: theme.dark ? Material.Dark : Material.Light
    Material.background: theme.background
    Material.foreground: theme.foreground
    Material.primary: theme.surface
    Material.accent: theme.accent
    Material.roundedScale: theme.radius
    property bool closingApproved: false
    property bool helpVisible: false
    property bool editingText: activeFocusItem !== null && (activeFocusItem instanceof TextInput || activeFocusItem instanceof TextEdit)
    Component.onCompleted: backend.refreshIntegration()
    Timer { interval: 5000; repeat: true; running: win.visible; onTriggered: backend.refreshIntegration() }
    Connections {
        target: backend
        function onPreviewStarting() { win.hide() }
        function onPreviewFinished() { win.show(); win.raise(); win.requestActivate() }
    }
    onClosing: function(event) {
        if (backend.dirty && !closingApproved) { event.accepted = false; discard.open() }
    }
    Shortcut { sequence: "Ctrl+S"; context: Qt.ApplicationShortcut; enabled: !keyCapture.visible; onActivated: { win.contentItem.forceActiveFocus(); backend.save() } }
    Shortcut { sequence: "Ctrl+Z"; context: Qt.ApplicationShortcut; enabled: !keyCapture.visible; onActivated: backend.revert() }
    Shortcut { sequence: "Ctrl+P"; context: Qt.ApplicationShortcut; enabled: !keyCapture.visible; onActivated: backend.preview() }
    Shortcut { sequence: "?"; enabled: !win.editingText && !keyCapture.visible; context: Qt.ApplicationShortcut; onActivated: win.helpVisible = !win.helpVisible }
    Shortcut { sequence: "Q"; enabled: !win.editingText && !keyCapture.visible; context: Qt.ApplicationShortcut; onActivated: win.close() }
    Item {
        anchors.fill: parent
        LayoutMirroring.enabled: translator.language !== "" && Qt.locale().textDirection === Qt.RightToLeft
        LayoutMirroring.childrenInherit: true
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 24; spacing: 12
            RowLayout {
                ColumnLayout {
                    spacing: 3
                    Label { text: "After Dark"; font.pixelSize: 24; font.bold: true }
                    Label { text: qsTr("The classics, after hours."); color: theme.secondary }
                }
                Item { Layout.fillWidth: true }
                ColumnLayout {
                    spacing: 0
                    Switch {
                        objectName: "idle-override"
                        text: qsTr("Override Omarchy screensaver")
                        checked: backend.idleOverride
                        enabled: backend.integrationKnown && !backend.integrationBusy
                        onToggled: backend.integration(checked ? "enable" : "disable")
                    }
                    Label {
                        Layout.alignment: Qt.AlignRight
                        text: backend.integrationBusy ? qsTr("Updating…") : !backend.integrationKnown ? qsTr("Checking Omarchy…")
                            : backend.idleOverride ? qsTr("After Dark handles idle playback") : qsTr("Omarchy handles idle playback")
                        color: theme.secondary; font.pixelSize: 11
                    }
                }
            }
            RowLayout {
                Label { text: qsTr("Start after") }
                SpinBox {
                    id: timeout
                    objectName: "idle-timeout"
                    from: 0; to: 86400; stepSize: 60; editable: true
                    value: backend.idleTimeout
                    enabled: backend.integrationKnown && !backend.integrationBusy
                    onValueModified: backend.idleTimeout = value
                    Layout.preferredWidth: 108; Layout.preferredHeight: 32
                    implicitHeight: 32
                    leftPadding: mirrored ? 26 : 8; rightPadding: mirrored ? 8 : 26
                    topPadding: 0; bottomPadding: 0
                    locale: { translator.language; return Qt.locale() }
                    textFromValue: function(seconds, locale) {
                        const decimals = seconds % 60 === 0 ? 0 : seconds % 6 === 0 ? 1 : 2
                        return (seconds / 60).toLocaleString(locale, 'f', decimals)
                    }
                    valueFromText: function(text, locale) { return Math.round(Number.fromLocaleString(locale, text) * 60) }
                    validator: DoubleValidator {
                        bottom: 0; top: 1440; decimals: 2
                        notation: DoubleValidator.StandardNotation
                        locale: timeout.locale.name
                    }
                    background: Rectangle {
                        color: theme.surface; radius: Math.min(4, theme.radius)
                        border.color: timeout.activeFocus ? theme.accent : theme.border
                    }
                    up.indicator: Rectangle {
                        x: timeout.mirrored ? 0 : timeout.width - width
                        width: 22; height: timeout.height / 2
                        color: timeout.up.pressed ? theme.selection : "transparent"
                        Text { anchors.centerIn: parent; text: "▴"; color: timeout.enabled && timeout.value < timeout.to ? theme.foreground : theme.secondary; font.pixelSize: 12 }
                    }
                    down.indicator: Rectangle {
                        x: timeout.mirrored ? 0 : timeout.width - width
                        y: timeout.height / 2; width: 22; height: timeout.height / 2
                        color: timeout.down.pressed ? theme.selection : "transparent"
                        Text { anchors.centerIn: parent; text: "▾"; color: timeout.enabled && timeout.value > timeout.from ? theme.foreground : theme.secondary; font.pixelSize: 12 }
                    }
                }
                Label { text: qsTr("minutes · 0 disables"); color: theme.secondary }
                Item { Layout.fillWidth: true }
                Label { text: qsTr("Interactive key"); color: theme.secondary }
                Button {
                    objectName: "interaction-key"; text: backend.interactionKey
                    Layout.preferredWidth: 120; Layout.preferredHeight: 32
                    onClicked: keyCapture.open()
                    ToolTip.visible: hovered; ToolTip.text: qsTr("Choose a key such as F10. Caps Lock can stay remapped to Control.")
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Switch {
                    objectName: "lock-override"
                    text: qsTr("Show screensaver when locked")
                    checked: backend.lockOverride
                    enabled: backend.integrationKnown && !backend.integrationBusy
                    onToggled: backend.integration(checked ? "lock-enable" : "lock-disable")
                }
                Label {
                    Layout.fillWidth: true; wrapMode: Text.Wrap
                    text: qsTr("Idle activation locks immediately. Activity reveals the password prompt.")
                    color: theme.secondary; font.pixelSize: 11
                }
            }
            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 24
                ColumnLayout {
                    Layout.preferredWidth: 280; Layout.fillHeight: true
                    TextField { id: search; objectName: "module-search"; Layout.fillWidth: true; placeholderText: qsTr("Find a screensaver"); selectByMouse: true; onTextChanged: backend.moduleSearch.query = text }
                    CheckBox { id: showCss; text: qsTr("Include CSS recreations"); onToggled: backend.moduleSearch.includeCss = checked }
                    Rectangle {
                        color: theme.surface; radius: theme.radius
                        Layout.fillWidth: true; Layout.fillHeight: true
                        SmoothList {
                            id: list; objectName: "module-list"; anchors.fill: parent; anchors.margins: 5
                            model: backend.moduleSearch
                            currentIndex: {
                                backend.moduleSearch.query
                                backend.moduleSearch.includeCss
                                return backend.moduleSearch.indexOf(backend.selected)
                            }
                            onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
                            Component.onCompleted: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
                            delegate: ItemDelegate {
                                id: moduleRow
                                required property string moduleId
                                required property string moduleName
                                required property string edition
                                width: ListView.view.width - 18
                                implicitHeight: 54
                                highlighted: backend.selected === moduleId
                                onClicked: backend.selected = moduleId
                                background: Rectangle {
                                    radius: theme.radius
                                    color: moduleRow.highlighted ? theme.selection : moduleRow.hovered ? Qt.alpha(theme.foreground, 0.06) : "transparent"
                                    border.color: theme.accent; border.width: moduleRow.highlighted ? 1 : 0
                                }
                                contentItem: Column {
                                    spacing: 3
                                    Label { width: parent.width; text: moduleRow.moduleName; textFormat: Text.PlainText; elide: Text.ElideRight }
                                    Label { width: parent.width; text: moduleRow.edition; textFormat: Text.PlainText; font.pixelSize: 10; color: theme.secondary; elide: Text.ElideRight }
                                }
                            }
                        }
                    }
                    Label { text: qsTr("%1 screensavers").arg(backend.moduleSearch.count.toLocaleString(Qt.locale(), 'f', 0)); color: theme.secondary }
                }
                ColumnLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10
                    RowLayout {
                        Label { text: backend.moduleName; textFormat: Text.PlainText; font.pixelSize: 22; font.bold: true; Layout.fillWidth: true }
                        Button { text: qsTr("Preview fullscreen"); onClicked: backend.preview() }
                    }
                    Rectangle {
                        visible: win.height >= 760
                        Layout.fillWidth: true; Layout.preferredHeight: Math.min(180, win.height * 0.20)
                        color: "black"; border.color: theme.border; border.width: 1; radius: theme.radius
                        WebEngineView {
                            id: preview
                            objectName: "module-preview"
                            anchors.fill: parent; anchors.margins: 2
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
                        Label { id: loadError; anchors.centerIn: parent; visible: false; text: qsTr("The preview could not load."); color: theme.error }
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
                                    Label { text: qsTr(fieldRow.modelData.label); textFormat: Text.PlainText; Layout.preferredWidth: 180; wrapMode: Text.WordWrap }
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
                            Label { visible: backend.fields.length === 0; text: qsTr("This module has no settings."); color: theme.secondary }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }
            }
            Label { visible: backend.error !== ""; text: backend.error; textFormat: Text.PlainText; color: theme.error; wrapMode: Text.Wrap; Layout.fillWidth: true }
            Label { visible: backend.notice !== ""; text: backend.notice; textFormat: Text.PlainText; color: theme.success; wrapMode: Text.Wrap; Layout.fillWidth: true }
            Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: theme.border }
            RowLayout {
                CheckBox { objectName: "real-screen"; text: qsTr("Use my real screen for desktop effects"); checked: backend.realScreen; onToggled: backend.realScreen = checked }
                Label { text: qsTr("May show sensitive content until dismissed. Captures stay in memory."); color: theme.secondary; font.pixelSize: 11; wrapMode: Text.Wrap; Layout.fillWidth: true }
            }
            RowLayout {
                CheckBox { objectName: "audio-enabled"; text: qsTr("Play original audio"); checked: !backend.muted; onToggled: backend.muted = !checked }
                Slider { objectName: "audio-volume"; Layout.preferredWidth: 160; from: 0; to: 1; value: backend.volume; onMoved: backend.volume = value; enabled: !backend.muted }
                Label { text: qsTr("Volume %1%").arg(Math.round(backend.volume * 100).toLocaleString(Qt.locale(), 'f', 0)); color: theme.secondary }
                Item { Layout.fillWidth: true }
                Label { text: (translator.language, backend.audioStatus); color: theme.secondary; font.pixelSize: 11 }
            }
            RowLayout {
                CheckBox { text: qsTr("Shuffle on each start"); checked: backend.shuffle; onToggled: backend.shuffle = checked }
                CheckBox { text: qsTr("All monitors"); checked: backend.allMonitors; onToggled: backend.allMonitors = checked }
                Item { Layout.fillWidth: true }
                Button { text: qsTr("Revert"); enabled: backend.dirty; onClicked: backend.revert() }
                Button { objectName: "apply"; text: qsTr("Apply"); highlighted: true; enabled: backend.dirty; onClicked: backend.save() }
            }
            Label { text: "After Dark © 1989–1998 Berkeley Systems · Browser preservation by Vortitron / Bryan Braun"; color: theme.secondary; font.pixelSize: 10 }
        }
    }
    Dialog {
        id: keyCapture; anchors.centerIn: parent; modal: true; focus: true
        popupType: Popup.Item
        title: qsTr("Choose an interaction key")
        standardButtons: Dialog.Cancel
        onOpened: captureFocus.forceActiveFocus()
        contentItem: FocusScope {
            id: captureFocus; focus: true; implicitWidth: 470; implicitHeight: keyText.implicitHeight
            Keys.onPressed: function(event) {
                event.accepted = true
                if (event.key === Qt.Key_Escape) keyCapture.reject()
                else if (!event.isAutoRepeat && !(event.modifiers & (Qt.ShiftModifier | Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)) && backend.captureInteractionKey(event.key)) keyCapture.accept()
            }
            Column {
                id: keyText; width: parent.width; spacing: 12
                Label { width: parent.width; wrapMode: Text.Wrap; text: qsTr("Press a single key to enter interactive mode on supported screensavers. Press it again to return; Esc always exits.") }
                Label { width: parent.width; wrapMode: Text.Wrap; text: backend.error; textFormat: Text.PlainText; color: theme.error }
            }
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
