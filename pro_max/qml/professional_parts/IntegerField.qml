import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

LgSpin {
    implicitHeight: theme.inputHeight
    implicitWidth: 132

    editable: true
    font.pixelSize: theme.fControl

    // 无障碍（F-A11Y-01）：调用点传 accessibleName（如「目标天数」）；未传时退回 LgSpin 默认。
    property string accessibleName: ""
    Accessible.name: accessibleName.length > 0
                    ? accessibleName
                    : qsTr("数值 ") + String(value)
}
