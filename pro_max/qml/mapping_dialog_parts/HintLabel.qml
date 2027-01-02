import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Label {
    property var host
Layout.fillWidth: true

color: host.muted
font.pixelSize: host.smallSize

textFormat: Text.PlainText
wrapMode: Text.WrapAnywhere
    }
