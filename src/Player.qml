import QtQuick
import QtQuick.Controls
import QtWebEngine

Window {
    id: player
    width: 1024; height: 768; visible: true; visibility: Window.FullScreen
    color: "black"; flags: Qt.Window | Qt.FramelessWindowHint
    title: "After Dark"
    WebEngineView {
        id: web
        objectName: "screensaver-webview"
        anchors.fill: parent
        url: backend.previewUrl; backgroundColor: "black"
        settings.playbackRequiresUserGesture: false
        settings.localStorageEnabled: false
        settings.fullScreenSupportEnabled: false
        focus: true
        userScripts.collection: [{
            name: "after-dark-host", injectionPoint: WebEngineScript.DocumentCreation,
            worldId: WebEngineScript.MainWorld, sourceCode: backend.hostScript
        }]
        onContextMenuRequested: function(request) { request.accepted = true }
        onLoadingChanged: function(request) {
            if (request.status === WebEngineView.LoadFailedStatus) failure.visible = true
            if (request.status === WebEngineView.LoadSucceededStatus) {
                forceActiveFocus()
                runJavaScript("window.AfterDarkInteraction?.setActive(" + playerInput.active + ")")
            }
        }
    }
    Connections {
        target: playerInput
        function onActiveChanged() { web.runJavaScript("window.AfterDarkInteraction?.setActive(" + playerInput.active + ")") }
    }
    Label {
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 20
        visible: playerInput.supported && (playerInput.active || tip.running)
        text: playerInput.active ? qsTr("Interactive mode · %1 returns to screensaver · Esc exits").arg(playerInput.keyName)
                                : qsTr("Press %1 to interact · Esc exits").arg(playerInput.keyName)
        color: "white"; padding: 8; font.pixelSize: 13
        background: Rectangle { color: "#b0000000" }
    }
    Timer { id: tip; interval: 8000; running: true }
    Label { id: failure; visible: false; anchors.centerIn: parent; text: qsTr("The screensaver could not load. Press any key to return."); color: "white" }
}
