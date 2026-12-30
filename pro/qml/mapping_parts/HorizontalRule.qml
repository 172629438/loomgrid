import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

Rectangle {
    property var host: null
    Layout.fillWidth: true
    Layout.preferredHeight: 1

    implicitHeight: 1
    color: theme.borderSubtle
}
