pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

Rectangle {
    property var host: null
    Layout.fillWidth: true
    Layout.preferredHeight: 1
    Layout.minimumHeight: 1
    Layout.maximumHeight: 1

    color: theme.borderSubtle
}
