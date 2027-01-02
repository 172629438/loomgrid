import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Rectangle {
    property var host
radius: host.radius
color: host.card
border.width: 1
border.color: host.line
    }
