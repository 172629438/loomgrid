pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

Rectangle {
    property var host: null
    Layout.preferredWidth: 1
    Layout.minimumWidth: 1
    Layout.maximumWidth: 1

    Layout.preferredHeight: 20
    Layout.alignment: Qt.AlignVCenter

    color: theme.borderSubtle
}
