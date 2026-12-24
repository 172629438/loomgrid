import QtQuick
import QtQuick.Controls

Rectangle {
    id: root

    required property string helpText

    implicitWidth: 18
    implicitHeight: 18

    radius: 9
    color: hover.hovered ? theme.accent : theme.bgRaised
    border.color: theme.lineSubtle

    Text {
        anchors.centerIn: parent
        text: "?"
        font.pixelSize: theme.fs1
        font.bold: true
        color: hover.hovered ? theme.accentInk : theme.textSecondary
    }

    HoverHandler {
        id: hover
    }

    ToolTip.visible: hover.hovered
    ToolTip.delay: 350
    ToolTip.timeout: 15000
    ToolTip.text: root.helpText
}
