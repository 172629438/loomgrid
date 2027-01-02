import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs
import "../../../qml_kit"

Label {
    property var host
property bool numeric: false
property bool centered: false

height: host.headerHeight

leftPadding: centered ? 0 : 10
rightPadding: centered ? 0 : 10

color: host.muted
font.pixelSize: host.smallSize
font.weight: Font.DemiBold

horizontalAlignment: centered
                     ? Text.AlignHCenter
                     : numeric
                       ? Text.AlignRight
                       : Text.AlignLeft

verticalAlignment: Text.AlignVCenter

elide: Text.ElideRight
textFormat: Text.PlainText
    }
