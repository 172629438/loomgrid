pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

Rectangle {
    property var host: null
    color: theme.surface
    border.width: 1
    border.color: theme.borderSubtle
    radius: theme.radiusPanel
}
