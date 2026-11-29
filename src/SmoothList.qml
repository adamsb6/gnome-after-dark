import QtQuick
import QtQuick.Controls

ListView {
    id: view
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    flickableDirection: Flickable.VerticalFlick
    reuseItems: true
    cacheBuffer: Math.max(0, height)
    // Use native touchpad pixel deltas, gesture phases and momentum.
    ScrollBar.vertical: ScrollBar {
        policy: ScrollBar.AlwaysOn
        minimumSize: 0.08
        width: 14
    }
}
