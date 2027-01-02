import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes
import "../../../qml_kit"


MouseArea {
id: grip

required property int sourceWidth

property bool reversed: false

property real pressPosition: 0
property int pressWidth: 0

signal resizeTo(int value)
signal resetRequested()

width: 9
height: parent.height

hoverEnabled: true

acceptedButtons: Qt.LeftButton

cursorShape: Qt.SplitHCursor

preventStealing: true

z: 5

onPressed: function(mouse) {
    pressPosition = mapToItem(
        tableHeader,
        mouse.x,
        mouse.y
    ).x

    pressWidth = sourceWidth
}

onPositionChanged: function(mouse) {
    if (!pressed)
        return

    const currentPosition = mapToItem(
        tableHeader,
        mouse.x,
        mouse.y
    ).x

    const delta = currentPosition - pressPosition

    resizeTo(
        Math.round(
            pressWidth + (reversed ? -delta : delta)
        )
    )
}

onDoubleClicked: resetRequested()

Rectangle {
    anchors.centerIn: parent

    width: grip.pressed || grip.containsMouse ? 2 : 1

    height: parent.height
            - (grip.pressed || grip.containsMouse ? 6 : 14)

    color: grip.pressed || grip.containsMouse
           ? theme.accent
           : theme.border
}
    }
