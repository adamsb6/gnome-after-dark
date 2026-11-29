import QtQuick
import "../src" as App

App.Player {
    property bool ready: false
    property bool interactive: false
    property bool correct: false
    property int answer: 0
    property int decoded: 0
    readonly property var view: contentItem.children.find(item => item.objectName === "screensaver-webview")
    Timer {
        interval: 50; repeat: true; running: true
        onTriggered: if (view) view.runJavaScript(`JSON.stringify((()=>{
          const sim=document.querySelector('after-dark-star-trek')?.saver;
          return {ready:!!sim?.q, interactive:!!sim?.interactive,
            answer:sim?.answers?.indexOf(sim.q?.[1])+1,
            correct:sim?.outcome==='CORRECT' && sim?.score===1,
            decoded:window.AfterDarkAudio?.status().decoded||0};
        })())`, function(result) {
            if (!result) return
            const value=JSON.parse(result)
            ready=value.ready; interactive=value.interactive; answer=value.answer || 0
            correct=value.correct; decoded=value.decoded
        })
    }
}
