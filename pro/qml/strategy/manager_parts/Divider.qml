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
    Layout.fillWidth: true
    Layout.preferredHeight: 1

    implicitHeight: 1
    color: theme.borderSubtle
}
