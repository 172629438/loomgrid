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
    Layout.preferredWidth: 1
    Layout.preferredHeight: 20

    implicitWidth: 1
    implicitHeight: 20

    color: theme.border
}
