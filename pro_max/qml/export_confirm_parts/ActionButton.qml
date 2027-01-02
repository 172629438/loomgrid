import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs
import "../../../qml_kit"

Button {
    Accessible.name: String(text || "").replace(/&/g, "")
    property var host
implicitHeight: host.controlHeight

leftPadding: 14
rightPadding: 14
topPadding: 4
bottomPadding: 4

focusPolicy: Qt.StrongFocus

onPressed: forceActiveFocus()
    }
