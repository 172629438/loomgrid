import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs
import "../../../qml_kit"

LgCheck {
    Accessible.name: qsTr("选择该行")
    property var host
width: 28
height: 28

padding: 0
spacing: 0

anchors.centerIn: parent

// 表格自身管理键盘导航，避免 Tab 被逐行复选框截获。
focusPolicy: Qt.NoFocus
hoverEnabled: true
    }
