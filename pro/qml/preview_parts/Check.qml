pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

LgCheck {
    property var host: null
    implicitHeight: theme.controlHeight

    font.pixelSize: host.px(theme.fControl, 13)

    hoverEnabled: true

    leftPadding: 0
    rightPadding: 2
}
