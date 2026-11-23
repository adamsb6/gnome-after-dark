import QtQuick
import QtQuick.Controls
import QtWebEngine

Window {
    id: player
    width: 1024; height: 768; visible: true; visibility: Window.FullScreen
    color: "black"; flags: Qt.Window | Qt.FramelessWindowHint
    title: "After Dark"
    WebEngineView {
        anchors.fill: parent
        url: backend.previewUrl; backgroundColor: "black"
        settings.playbackRequiresUserGesture: false
        settings.localStorageEnabled: false
        settings.fullScreenSupportEnabled: false
        userScripts.collection: [{
            name: "after-dark-host", injectionPoint: WebEngineScript.DocumentCreation,
            worldId: WebEngineScript.MainWorld, sourceCode: backend.hostScript
        }]
        onContextMenuRequested: function(request) { request.accepted = true }
        onLoadingChanged: function(request) {
            if (request.status === WebEngineView.LoadFailedStatus) failure.visible = true
        }
    }
    Label { id: failure; visible: false; anchors.centerIn: parent; text: qsTr("The screensaver could not load. Press any key to return."); color: "white" }
}
