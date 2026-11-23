import QtQuick
import QtWebEngine

Window {
    width: 640; height: 480; visible: true
    property string audioStatus: ""
    property bool finished: false
    WebEngineView {
        id: view
        anchors.fill: parent
        url: backend.previewUrl
        settings.playbackRequiresUserGesture: false
        userScripts.collection: [{name: "host", injectionPoint: WebEngineScript.DocumentCreation,
            worldId: WebEngineScript.MainWorld, sourceCode: backend.hostScript}]
    }
    Timer {
        interval: 100; running: true; repeat: true
        onTriggered: view.runJavaScript("JSON.stringify(window.AfterDarkAudio?.status() || {})", function(result) {
            audioStatus = result || "";
            if (result && JSON.parse(result).active > 0) finished = true;
        })
    }
}
