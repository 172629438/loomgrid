import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Caption {
    Layout.fillWidth: true
    Layout.minimumWidth: 0

    font.pixelSize: theme.fControl

    elide: Text.ElideRight
}
