import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import qs.Commons as Commons
import qs.Ui as Ui

Ui.Panel {
    id: root
    moduleName: "io.github.adamsb6.after-dark"
    manageIpc: false
    property var anchorItem: null
    property var hostWidget: null
    property var options: []
    property string selected: ""
    property string error: ""
    property var pendingCommand: []
    Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

    function refresh() {
        if (!catalog.running) catalog.running = true
        if (!config.running) config.running = true
    }
    function open() { refresh(); root.controller.show() }
    function toggle() { root.opened ? root.close() : root.open() }
    function choose(value) {
        if (setter.running || !root.options.some(o => o.value === value)) return
        setter.command = ["omarchy-after-dark", "select", value]
        setter.running = true
    }
    function launch() {
        if (!root.selected || setter.running) return
        root.close()
        root.pendingCommand = ["omarchy-after-dark", "launch", "--force", "--module", root.selected]
        launchDelay.restart()
    }
    Timer {
        id: launchDelay
        interval: Commons.Style.duration(200) + 40
        onTriggered: Quickshell.execDetached(root.pendingCommand)
    }
    Process {
        id: catalog
        command: ["omarchy-after-dark", "list", "--json"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    if (text.length > 2 * 1024 * 1024) throw Error("Oversized catalog")
                    const entries = JSON.parse(text)
                    if (!Array.isArray(entries) || entries.length > 512) throw Error("Invalid catalog")
                    root.options = entries.filter(m => /^[a-z0-9-]+$/.test(m.id) && typeof m.name === "string" && m.name.length <= 128)
                        .map(m => ({ value: m.id, label: m.name, description: String(m.edition || "").slice(0, 128) }))
                } catch (_) { root.error = strings.t("unavailable") }
            }
        }
        onExited: function(code) { if (code) root.error = strings.t("unavailable") }
    }
    Process {
        id: config
        command: ["omarchy-after-dark", "settings", "--json"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    if (text.length > 1024 * 1024) throw Error("Oversized settings")
                    const value = JSON.parse(text).selected
                    if (typeof value !== "string" || !/^[a-z0-9-]+$/.test(value)) throw Error("Invalid selection")
                    root.selected = value; root.error = ""
                } catch (_) { root.error = strings.t("unavailable") }
            }
        }
        onExited: function(code) { if (code) root.error = strings.t("unavailable") }
    }
    Process {
        id: setter
        onExited: function(code) {
            if (code) root.error = strings.t("saveFailed")
            else root.refresh()
        }
    }
    Ui.KeyboardPanel {
        id: popup
        anchorItem: root.anchorItem
        owner: root.hostWidget || root
        bar: root.bar
        open: root.opened
        centerOnBar: false
        contentWidth: popup.fittedContentWidth(Commons.Style.space(360))
        contentHeight: popup.fittedContentHeight(popup.loadedContentHeight)
        focusTarget: popup.loadedContent
        content: FocusScope {
            implicitHeight: contents.implicitHeight
            Keys.onEscapePressed: root.close()
            ColumnLayout {
                id: contents
                width: parent.width
                spacing: Commons.Style.spacing.panelGap
                Text { text: "After Dark"; textFormat: Text.PlainText; color: Commons.Color.foreground; font.family: Commons.Style.font.family; font.pixelSize: Commons.Style.font.heading; font.bold: true }
                Ui.SearchableDropdown {
                    Layout.fillWidth: true
                    label: strings.t("screensaver")
                    value: root.selected
                    options: root.options
                    enabled: !setter.running
                    onChanged: function(value) { root.choose(value) }
                }
                Text {
                    visible: root.error !== ""
                    text: root.error; textFormat: Text.PlainText; color: Commons.Color.urgent
                    font.family: Commons.Style.font.family; font.pixelSize: Commons.Style.font.body
                    wrapMode: Text.Wrap; Layout.fillWidth: true
                }
                Ui.Button { text: strings.t("launch"); Layout.fillWidth: true; focusable: true; bordered: true; enabled: root.selected !== "" && !setter.running; onClicked: root.launch() }
                Ui.Button { text: strings.t("settings"); Layout.fillWidth: true; focusable: true; onClicked: { root.close(); Quickshell.execDetached(["omarchy-after-dark", "open"]) } }
            }
        }
    }
}
