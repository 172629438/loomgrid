import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../../../../qml_kit"


Item {
id: chevron

required property color stroke

property bool expanded: true

implicitWidth: 12
implicitHeight: 12

rotation: expanded ? 0 : -90

Rectangle {
    width: 6.5
    height: 1.5

    radius: 0.75

    color: chevron.stroke

    anchors.centerIn: parent
    anchors.horizontalCenterOffset: -2
    anchors.verticalCenterOffset: 0.5

    rotation: 45
    antialiasing: true
}

Rectangle {
    width: 6.5
    height: 1.5

    radius: 0.75

    color: chevron.stroke

    anchors.centerIn: parent
    anchors.horizontalCenterOffset: 2
    anchors.verticalCenterOffset: 0.5

    rotation: -45
    antialiasing: true
}
    }
