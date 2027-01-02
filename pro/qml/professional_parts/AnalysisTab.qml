import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../../../qml_kit"


TabButton {
    Accessible.name: String(text || "").replace(/&/g, "")
id: tab

implicitHeight: theme.tabHeight

contentItem: Text {
    text: tab.text

    color: tab.checked ? theme.textPrimary : theme.textSecondary

    font.pixelSize: theme.fControl
    font.weight: tab.checked ? Font.DemiBold : Font.Normal

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
}

background: Rectangle {
    color: tab.down
           ? theme.surfacePressed
           : tab.hovered
             ? theme.surfaceHover
             : theme.transparent

    radius: theme.radiusCtl

    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom

        width: Math.min(60, parent.width - 20)
        height: 3

        visible: tab.checked

        radius: 1.5
        color: theme.accent
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: 2

        visible: tab.visualFocus

        color: theme.transparent
        radius: theme.radiusCtl

        border.width: 1
        border.color: theme.focus
    }
}
    }
