import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

Rectangle {
    property var host: null
    implicitWidth: 1
    implicitHeight: 20

    color: host.t.borderSubtle
}
