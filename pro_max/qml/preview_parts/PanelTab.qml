import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../strategy" as Strategy
import "../../../qml_kit"


Button {
    Accessible.name: String(text || "").replace(/&/g, "")
id: tabControl

property bool selected: false

hoverEnabled: true
focusPolicy: Qt.StrongFocus

implicitHeight: theme.tabHeight
implicitWidth: 56

padding: 0

font.pixelSize: theme.fControl
font.bold: selected

background: Rectangle {
    radius: theme.radiusCtl

    color: tabControl.down
           ? theme.surfacePressed
           : tabControl.hovered
             ? theme.surfaceHover
             : theme.transparent

    Behavior on color {
        ColorAnimation { duration: theme.motionOn ? theme.dur1 : 0 }
    }

    border.width: tabControl.visualFocus ? 2 : 0
    border.color: theme.focus
}

contentItem: Text {
    text: tabControl.text
    font: tabControl.font

    color: tabControl.selected
           ? theme.accent
           : theme.textSecondary

    Behavior on color {
        ColorAnimation { duration: theme.motionOn ? theme.dur1 : 0 }
    }

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter

    textFormat: Text.PlainText
}
    }
