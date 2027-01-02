pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

LgCombo {
    Accessible.name: displayText.length > 0 ? displayText : qsTr("选项")
    property var host: null
    implicitHeight: theme.controlHeight

    font.pixelSize: host.px(theme.fControl, 13)

    hoverEnabled: true

    wheelEnabled: false
}
