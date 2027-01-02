import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"


Button {
    Accessible.name: String(text || "").replace(/&/g, "")
id: control

property bool selected: false

hoverEnabled: true

implicitHeight: 34
implicitWidth: contentItem.implicitWidth + 20

leftPadding: 10
rightPadding: 10
topPadding: 0
bottomPadding: 0

font.pixelSize: theme.fControl
font.bold: selected

background: Rectangle {
    radius: theme.radiusCtl

    color: control.down
           ? theme.surfacePressed
           : control.hovered
             ? theme.surfaceHover
             : theme.transparent

    border.width: control.visualFocus ? 2 : 0
    border.color: theme.focus

    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom

        width: parent.width - 20
        height: 2

        radius: 1

        visible: control.selected

        color: theme.accent
    }
}

contentItem: Text {
    text: control.text
    font: control.font

    color: control.selected
           ? theme.accent
           : theme.textSecondary

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter

    textFormat: Text.PlainText
}
    }
