pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

B {
    implicitWidth: 28

    text: "?"
    quiet: true

    leftPadding: 4
    rightPadding: 4

    hint: qsTr("查看说明")

    Accessible.name: qsTr("查看说明")
}
