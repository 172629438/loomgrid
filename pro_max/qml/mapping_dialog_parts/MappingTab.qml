import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

TabButton {
    Accessible.name: String(text || "").replace(/&/g, "")
    property var host
id: mappingTab

implicitHeight: host.tabHeight
implicitWidth: 116

leftPadding: 14
rightPadding: 14
topPadding: 0
bottomPadding: 0

hoverEnabled: true

contentItem: Label {
    text: mappingTab.text

    color: !mappingTab.enabled
           ? host.muted
           : mappingTab.checked ? host.accent : host.ink

    font.pixelSize: host.bodySize
    font.bold: mappingTab.checked

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
    textFormat: Text.PlainText
}

background: Rectangle {
    color: mappingTab.hovered || mappingTab.checked
           ? host.accentWash
           : "transparent"

    Behavior on color {
        ColorAnimation { duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0 }
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 10
        anchors.rightMargin: 10

        height: theme.indicatorHeight
        radius: theme.indicatorRadius

        visible: opacity > 0.01
        opacity: mappingTab.checked ? 1 : 0
        scale: mappingTab.checked ? 1 : 0.6
        transformOrigin: Item.Bottom
        color: theme.accentTop

        Behavior on opacity {
            NumberAnimation { duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0; easing.type: Easing.OutCubic }
        }

        Behavior on scale {
            NumberAnimation { duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0; easing.type: Easing.OutCubic }
        }
    }
}
    }
