import QtQuick
import QtWebEngine
Window {
    width: 800; height: 600; visible: true
    property bool bridgeActive: false
    property bool ready: false
    property real gravityX: 0
    WebEngineView {
        id: web; anchors.fill: parent; focus: true; url: backend.previewUrl
        userScripts.collection: [{name: "host", injectionPoint: WebEngineScript.DocumentCreation,
            worldId: WebEngineScript.MainWorld, sourceCode: backend.hostScript}]
        onLoadingChanged: function(request) { if (request.status === WebEngineView.LoadSucceededStatus) forceActiveFocus() }
    }
    Connections { target: playerInput; function onActiveChanged() { web.runJavaScript("window.AfterDarkInteraction?.setActive(" + playerInput.active + ")") } }
    Timer {
        interval: 100; running: true; repeat: true
        onTriggered: web.runJavaScript("JSON.stringify({active:window.AfterDarkInteraction?.active,cow:!!document.querySelector('after-dark-marbles-tilt')?._cow,g:document.querySelector('after-dark-marbles-tilt')?.sim?.gx||0})", function(result) {
            if (!result) return
            const value=JSON.parse(result)
            bridgeActive=value.active===true;ready=value.cow===true;gravityX=value.g
        })
    }
}
