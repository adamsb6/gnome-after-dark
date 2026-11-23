import QtQuick
import QtWebEngine

Window {
    width: renderWidth; height: renderHeight; visible: true; color: "black"
    WebEngineView {
        anchors.fill: parent
        url: backend.previewUrl; backgroundColor: "black"
        settings.playbackRequiresUserGesture: false
        settings.localStorageEnabled: false
        userScripts.collection: [{name: "after-dark-host", injectionPoint: WebEngineScript.DocumentCreation,
            worldId: WebEngineScript.MainWorld, sourceCode: backend.hostScript}]
        onContextMenuRequested: function(request) { request.accepted = true }
    }
}
