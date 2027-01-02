import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs
import "../../../qml_kit"

Item {
    property var host
id: cell

required property string value

property string field: ""
property string hint: value

property bool customValue: false
property bool currentCell: false
property bool beingEdited: false

readonly property bool numeric:
    field === "mult" || field === "bill"

readonly property string displayValue:
    field === "bill" && value.trim().length === 0
    ? "—"
    : value

signal picked(int modifiers)
signal editRequested()

height: host.rowHeight

Rectangle {
    anchors.fill: parent
    anchors.margins: 2

    radius: Math.min(host.radius, 4)

    visible: cell.numeric
             && !cell.beingEdited
             && (cell.currentCell || cellMouse.containsMouse)

    color: cellMouse.containsMouse
           ? host.accentWash
           : "transparent"

    border.width: cell.currentCell ? 1 : 0
    border.color: host.accent
}

// 自定义状态只在对应数字左侧显示标记，不改变整行背景。
Rectangle {
    visible: cell.numeric
             && cell.customValue
             && !cell.beingEdited

    width: 6
    height: 6
    radius: 3

    anchors.left: parent.left
    anchors.leftMargin: 9
    anchors.verticalCenter: parent.verticalCenter

    color: host.accent
}

Label {
    anchors.fill: parent

    leftPadding: cell.numeric && cell.customValue ? 21 : 10
    rightPadding: 10

    visible: !cell.beingEdited

    text: cell.displayValue
    textFormat: Text.PlainText

    color: cell.field === "bill"
           && cell.displayValue === "—"
           ? host.muted
           : host.ink

    horizontalAlignment: cell.numeric
                         ? Text.AlignRight
                         : Text.AlignLeft

    verticalAlignment: Text.AlignVCenter

    elide: cell.numeric
           ? Text.ElideLeft
           : Text.ElideRight
}

MouseArea {
    id: cellMouse

    anchors.fill: parent

    enabled: !cell.beingEdited
    hoverEnabled: true

    cursorShape: cell.numeric
                 ? Qt.IBeamCursor
                 : Qt.ArrowCursor

    onClicked: function(mouse) {
        cell.picked(mouse.modifiers)
    }

    onDoubleClicked: function(mouse) {
        if (cell.numeric
                && !(mouse.modifiers & Qt.ControlModifier)
                && !(mouse.modifiers & Qt.ShiftModifier)) {
            cell.editRequested()
        }
    }
}

ToolTip.visible: cellMouse.containsMouse
                 && !cell.beingEdited
                 && cell.hint.length > 0

ToolTip.text: cell.hint
ToolTip.delay: 500
    }
