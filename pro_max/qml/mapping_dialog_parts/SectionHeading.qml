import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Label {
    property var host
Layout.fillWidth: true

color: host.ink
font.pixelSize: host.bodySize + 1
font.bold: true

textFormat: Text.PlainText
elide: Text.ElideRight
    }
