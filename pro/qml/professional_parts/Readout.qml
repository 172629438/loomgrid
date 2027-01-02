import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../../../qml_kit"


TextInput {
id: readout

readOnly: true
selectByMouse: true
activeFocusOnTab: true

clip: true

color: theme.textPrimary
selectionColor: theme.selection
selectedTextColor: theme.textPrimary

font.pixelSize: theme.fBody

verticalAlignment: TextInput.AlignVCenter

Accessible.name: text

HoverHandler {
    id: readoutHover
}

ToolTip.visible:
    readoutHover.hovered && readout.contentWidth > readout.width

ToolTip.delay: 500
ToolTip.text: readout.text
    }
