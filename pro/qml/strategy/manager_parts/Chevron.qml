pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

Item {
    property var host: null
    id: chevron

    property bool expanded: false
    property color strokeColor: theme.textSecondary

    implicitWidth: 16
    implicitHeight: 16

    rotation: expanded ? 90 : 0

    Rectangle {
        x: Math.round((chevron.width - 6) / 2)
        y: Math.round(chevron.height / 2) - 3

        width: 7
        height: 1.5
        radius: 0.75

        rotation: 45
        color: chevron.strokeColor
        antialiasing: true
    }

    Rectangle {
        x: Math.round((chevron.width - 6) / 2)
        y: Math.round(chevron.height / 2) + 1

        width: 7
        height: 1.5
        radius: 0.75

        rotation: -45
        color: chevron.strokeColor
        antialiasing: true
    }
}
